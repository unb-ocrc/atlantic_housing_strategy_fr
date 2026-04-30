import dash
from dash import html, dcc, Input, Output
import dash_ag_grid as dag
import pandas as pd
import os

# =========================================================
# LOAD DATA
# =========================================================
df = pd.read_excel("2026-04-07 Final_Barriers_Initiatives_fr_fixed (3) - Copy.xlsx", sheet_name="Sheet1")

# =========================================================
# PREPROCESS
# =========================================================
df["ID"] = df["ID"].astype(str).str.strip()
df["Calendrier"] = df["Calendrier"].astype(str)
df["Filtrage - Contributeurs - Catégories"] = df["Filtrage - Contributeurs - Catégories"].fillna("")
df["stakeholder_tokens"] = df["Filtrage - Contributeurs - Catégories"].apply(lambda x: [v.strip() for v in str(x).split(",") if v.strip()])
df["has_image"] = df["ID"].apply(lambda x: os.path.exists(f"assets/{x}.png"))

# Normalize status columns
status_cols = ["Statut N.-B.", "Statut N.-É", "Statut Î.-P.-É.", "Statut T.-N.-L.", "Régional"]
for col in status_cols:
    df[col] = df[col].fillna("-").astype(str).str.strip()

# Rename status columns to safe field names (dots break AG Grid field parser)
df = df.rename(columns={
    "Statut N.-B.":    "statut_nb",
    "Statut N.-É":     "statut_ne",
    "Statut Î.-P.-É.": "statut_ipe",
    "Statut T.-N.-L.": "statut_tnl",
})

df_all = df.copy()

# =========================================================
# FILTER HELPER
# =========================================================
def apply_filters(df, categories, subcategories, stakeholders):
    filtered = df.copy()
    if categories:    filtered = filtered[filtered["Catégorie"].isin(categories)]
    if subcategories: filtered = filtered[filtered["Sous-catégorie"].isin(subcategories)]
    if stakeholders:  filtered = filtered[filtered["stakeholder_tokens"].apply(lambda x: any(v in x for v in stakeholders))]
    return filtered

# =========================================================
# DASH APP
# =========================================================
app = dash.Dash(__name__, suppress_callback_exceptions=True)
server = app.server

# =========================================================
# STATUS CELL STYLE
# =========================================================
status_style = {
    "styleConditions": [
        {"condition": "params.value == '-'",
         "style": {"backgroundColor": "#f3f4f6", "textAlign": "center"}},
        {"condition": "params.value == 'En attente'",
         "style": {"backgroundColor": "#fed7aa", "textAlign": "center", "fontWeight": "600"}},
        {"condition": "params.value == 'En cours'",
         "style": {"backgroundColor": "#fef3c7", "textAlign": "center", "fontWeight": "600"}},
        {"condition": "params.value == 'Terminé' || params.value == 'En action' || params.value == 'Terminé / En action'",
         "style": {"backgroundColor": "#bbf7d0", "textAlign": "center", "fontWeight": "600"}},
    ]
}

status_col_def = {
    "cellStyle": status_style,
    "valueFormatter": {"function": "String(params.value)"},
    "width": 90,
}

# =========================================================
# LAYOUT
# =========================================================
app.layout = html.Div(
    className="page",
    children=[
        html.Div(
            className="sidebar",
            children=[
                html.H3("Filtres"),
                dcc.Dropdown(id="category-filter",    multi=True, placeholder="Catégorie",                        style={"marginBottom": "12px"}),
                dcc.Dropdown(id="subcategory-filter", multi=True, placeholder="Sous-catégorie",                   style={"marginBottom": "12px"}),
                dcc.Dropdown(id="stakeholder-filter", multi=True, placeholder="Groupe propriétaire/contributeur", style={"marginBottom": "16px"}),
                html.Button("Effacer les filtres", id="clear-filters", n_clicks=0,
                            style={"backgroundColor": "#dc2626", "color": "white", "border": "none",
                                   "padding": "8px 14px", "borderRadius": "4px", "cursor": "pointer", "width": "100%"})
            ],
        ),
        html.Div(
            className="content",
            children=[
                html.H1("Feuille de route innovante pour la construction de logements dans le Canada atlantique"),
                dcc.Tabs(id="tabs", value="tracking", children=[
                    dcc.Tab(label="Vue du tableau de bord", value="dashboard"),
                    dcc.Tab(label="Vue des initiatives",    value="initiatives"),
                    dcc.Tab(label="Suivi des initiatives",  value="tracking"),
                ]),
                html.Div(id="tab-content")
            ],
        ),
    ],
)

# =========================================================
# CASCADING FILTER OPTIONS
# =========================================================
@app.callback(
    Output("category-filter",    "options"),
    Output("subcategory-filter", "options"),
    Output("stakeholder-filter", "options"),
    Output("category-filter",    "value"),
    Output("subcategory-filter", "value"),
    Output("stakeholder-filter", "value"),
    Input("category-filter",    "value"),
    Input("subcategory-filter", "value"),
    Input("stakeholder-filter", "value"),
)
def sync_filter_options(categories, subcategories, stakeholders):
    filtered_df = apply_filters(df_all, categories, subcategories, stakeholders)
    category_opts    = sorted(filtered_df["Catégorie"].dropna().unique())
    subcategory_opts = sorted(filtered_df["Sous-catégorie"].dropna().unique())
    stakeholder_opts = sorted({v for t in filtered_df["stakeholder_tokens"] for v in t})
    categories    = [v for v in categories    or [] if v in category_opts]    or None
    subcategories = [v for v in subcategories or [] if v in subcategory_opts] or None
    stakeholders  = [v for v in stakeholders  or [] if v in stakeholder_opts] or None
    return category_opts, subcategory_opts, stakeholder_opts, categories, subcategories, stakeholders

# =========================================================
# CLEAR FILTERS
# =========================================================
@app.callback(
    Output("category-filter",    "value", allow_duplicate=True),
    Output("subcategory-filter", "value", allow_duplicate=True),
    Output("stakeholder-filter", "value", allow_duplicate=True),
    Input("clear-filters", "n_clicks"),
    prevent_initial_call=True,
)
def clear_filters(_):
    return None, None, None

# =========================================================
# MAIN RENDER
# =========================================================
@app.callback(
    Output("tab-content", "children"),
    Input("tabs",              "value"),
    Input("category-filter",    "value"),
    Input("subcategory-filter", "value"),
    Input("stakeholder-filter", "value"),
)
def render_tab(tab, categories, subcategories, stakeholders):
    filtered_all = apply_filters(df_all, categories, subcategories, stakeholders)

    if tab == "dashboard":
        filtered_images = filtered_all[filtered_all["has_image"]]
        return html.Div([
            html.Img(
                src=f"/assets/{i}.png",
                style={"width": "100%", "marginBottom": "24px"}
            )
            for i in filtered_images["ID"]
        ])

    elif tab == "initiatives":
        return dag.AgGrid(
            className="ag-theme-alpine",
            columnDefs=[
                {"headerName": "Initiative", "field": "Initiative", "autoHeight": True, "minWidth": 300, "flex": 1},
                {"headerName": "Catégorie",  "field": "Catégorie",  "autoHeight": True, "minWidth": 160},
                {"headerName": "Calendrier", "field": "Calendrier", "width": 130},
            ],
            rowData=filtered_all.to_dict("records"),
            defaultColDef={
                "resizable": True,
                "sortable": True,
                "wrapText": True,
                "autoHeight": True,
                "cellStyle": {"whiteSpace": "normal", "lineHeight": "1.4"}
            },
            dashGridOptions={"domLayout": "normal", "rowHeight": 72},
            style={"height": "520px"},
        )

    elif tab == "tracking":
        return dag.AgGrid(
            className="ag-theme-alpine",
            columnDefs=[
                {"headerName": "Initiative",                "field": "Initiative",                    "autoHeight": True, "minWidth": 230, "flex": 1},
                {"headerName": "Catégorie",                 "field": "Catégorie",                     "width": 120},
                {"headerName": "N.-B.",                     "field": "statut_nb",                     **status_col_def},
                {"headerName": "N.-É.",                     "field": "statut_ne",                     **status_col_def},
                {"headerName": "Î.-P.-É.",                  "field": "statut_ipe",                    **status_col_def},
                {"headerName": "T.-N.-L.",                  "field": "statut_tnl",                    **status_col_def},
                {"headerName": "Régional",                  "field": "Régional",                      **status_col_def, "width": 100},
                {"headerName": "Notes sur les indicateurs", "field": "Remarques sur les indicateurs", "autoHeight": True, "minWidth": 140, "flex": 1},
            ],
            rowData=filtered_all.to_dict("records"),
            defaultColDef={
                "resizable": True,
                "wrapText": True,
                "autoHeight": True,
            },
            dashGridOptions={"rowHeight": 72, "domLayout": "normal"},
            style={"height": "520px"},
        )

# =========================================================
# RUN
# =========================================================
if __name__ == "__main__":
    app.run(debug=True)