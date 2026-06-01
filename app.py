import streamlit as st
import pandas as pd
import plotly.express as px
import random

st.set_page_config(
    page_title="Dashboard SUS - Análise Completa",
    layout="wide"
)

@st.cache_data
def carregar_e_unificar_dados():
    arquivo_qtd = "dados_datasus_quantidade1_aih.csv"
    arquivo_val = "dados_datasus_valor1_total.csv"

    try:
        df_qtd_raw = pd.read_csv(arquivo_qtd, sep=";", encoding="utf-8-sig", dtype=str)
        df_val_raw = pd.read_csv(arquivo_val, sep=";", encoding="utf-8-sig", dtype=str)
    except Exception as e:
        st.error(f"Falha ao carregar arquivos locais: {e}")
        st.stop()

    df_qtd_raw.columns = df_qtd_raw.columns.str.replace("\ufeff", "", regex=False).str.strip()
    df_val_raw.columns = df_val_raw.columns.str.replace("\ufeff", "", regex=False).str.strip()

    df_qtd = df_qtd_raw.rename(columns={"QUANTIDADE_APROVADA": "Quantidade"})
    df_val = df_val_raw.rename(columns={"VALOR_TOTAL": "Valor"})

    df_qtd["Quantidade"] = pd.to_numeric(df_qtd["Quantidade"], errors="coerce").fillna(0)

    df_val["Valor"] = (
        df_val["Valor"]
        .astype(str)
        .str.replace(".", "", regex=False)
        .str.replace(",", ".", regex=False)
    )
    df_val["Valor"] = pd.to_numeric(df_val["Valor"], errors="coerce").fillna(0)

    for df_temp in [df_qtd, df_val]:
        df_temp["ANO"] = pd.to_numeric(df_temp["ANO"], errors="coerce")
        df_temp["MES"] = pd.to_numeric(df_temp["MES"], errors="coerce")

    df_qtd = df_qtd.dropna(subset=["MUNICIPIO", "SUBGRUPO_PROCED", "ANO", "MES"])
    df_val = df_val.dropna(subset=["MUNICIPIO", "SUBGRUPO_PROCED", "ANO", "MES"])

    df_qtd = df_qtd.groupby(
        ["MUNICIPIO", "SUBGRUPO_PROCED", "ANO", "MES"],
        as_index=False
    )["Quantidade"].sum()

    df_val = df_val.groupby(
        ["MUNICIPIO", "SUBGRUPO_PROCED", "ANO", "MES"],
        as_index=False
    )["Valor"].sum()

    df_completo = pd.merge(
        df_qtd,
        df_val,
        on=["MUNICIPIO", "SUBGRUPO_PROCED", "ANO", "MES"],
        how="outer"
    ).fillna(0)

    df_completo = df_completo[
        ~df_completo["MUNICIPIO"].astype(str).str.contains(
            "Fonte:|Notas:|Dados referentes|A partir do processamento|Até maio|De junho",
            case=False,
            regex=True,
            na=False
        )
    ]

    df_completo["Data"] = pd.to_datetime(
        df_completo["ANO"].astype(int).astype(str) + "-" +
        df_completo["MES"].astype(int).astype(str).str.zfill(2) + "-01",
        errors="coerce"
    )

    df_completo["Mes_Ano"] = df_completo["Data"].dt.strftime("%m/%y")

    df_completo["NOME_MUNICIPIO"] = (
        df_completo["MUNICIPIO"]
        .astype(str)
        .str.replace(r"^\d+\s*", "", regex=True)
        .str.title()
    )

    df_completo["NOME_PROCEDIMENTO"] = (
        df_completo["SUBGRUPO_PROCED"]
        .astype(str)
        .str.replace(r"^\d+\s*", "", regex=True)
        .str.title()
    )

    df_completo = df_completo[
        (df_completo["Data"] >= "2024-01-01") &
        (df_completo["Data"] <= "2026-01-01")
    ]

    return df_completo.sort_values("Data")


try:
    df = carregar_e_unificar_dados()
    if df.empty:
        st.warning("A base de dados está vazia para o período selecionado.")
        st.stop()
except Exception as e:
    st.error(f"Erro crítico: {e}")
    st.stop()


st.sidebar.header("⚙️ Configurações")

todos_municipios = sorted(df["NOME_MUNICIPIO"].unique())

if st.sidebar.button("🎲 Sorteio Aleatório"):
    selecao_padrao = random.sample(todos_municipios, min(len(todos_municipios), 5))
else:
    selecao_padrao = todos_municipios[:5]

municipios_selecionados = st.sidebar.multiselect(
    "Selecione os Municípios:",
    options=todos_municipios,
    default=selecao_padrao
)

if len(municipios_selecionados) > 5:
    st.sidebar.warning("Para gráficos mais legíveis, selecione no máximo 5 municípios.")

df_filtrado = df[df["NOME_MUNICIPIO"].isin(municipios_selecionados)]


st.title("🏥 Dashboard de Produção Hospitalar SUS")
st.markdown("### 📊 Visão Geral do Período")

c1, c2, c3, c4 = st.columns(4)

with c1:
    st.metric("Qtd Total", f"{df['Quantidade'].sum():,.0f}".replace(",", "."))

with c2:
    st.metric(
        "Valor Total",
        f"R$ {df['Valor'].sum():,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )

with c3:
    st.metric("Média Qtd", f"{df['Quantidade'].mean():,.2f}".replace(".", ","))

with c4:
    st.metric(
        "Média Valor",
        f"R$ {df['Valor'].mean():,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )

st.markdown("---")

tab_geral, tab_sazonalidade, tab_estatistica, tab_rankings, tab_procedimentos = st.tabs([
    "📈 Evolução Temporal",
    "🔥 Sazonalidade",
    "📊 Análise Estatística",
    "🏆 Rankings",
    "🩺 Procedimentos"
])


with tab_geral:
    st.subheader("🌍 Evolução Total Geral")

    df_tendencia_geral = df.groupby(["Data", "Mes_Ano"])[["Quantidade", "Valor"]].sum().reset_index()

    metrica_macro = st.radio(
        "Escolha a métrica geral:",
        ["Valor", "Quantidade"],
        horizontal=True,
        key="macro"
    )

    cor_macro = "#2E86AB" if metrica_macro == "Quantidade" else "#D1495B"

    fig_macro = px.line(
        df_tendencia_geral.sort_values("Data"),
        x="Mes_Ano",
        y=metrica_macro,
        markers=True,
        title=f"Tendência Global - {metrica_macro}"
    )

    fig_macro.update_traces(
        line=dict(color=cor_macro, width=4),
        marker=dict(size=8, color=cor_macro)
    )

    fig_macro.update_layout(
        xaxis_title="Mês/Ano",
        yaxis_title=metrica_macro,
        showlegend=False
    )

    st.plotly_chart(fig_macro, use_container_width=True)

    st.subheader("📍 Evolução dos Municípios Selecionados")

    metrica_ev = st.radio(
        "Métrica:",
        ["Quantidade", "Valor"],
        horizontal=True,
        key="ev"
    )

    fig_line = px.line(
        df_filtrado.sort_values("Data"),
        x="Mes_Ano",
        y=metrica_ev,
        color="NOME_MUNICIPIO",
        markers=True,
        color_discrete_sequence=px.colors.qualitative.Set2,
        title=f"Comparativo por Município - {metrica_ev}"
    )

    fig_line.update_traces(line=dict(width=3), marker=dict(size=7))
    fig_line.update_layout(
        xaxis_title="Mês/Ano",
        yaxis_title=metrica_ev,
        legend_title="Município"
    )

    st.plotly_chart(fig_line, use_container_width=True)


with tab_sazonalidade:
    st.subheader("🔥 Concentração Mensal por Município")

    metrica_heat = st.radio(
        "Métrica para o mapa:",
        ["Quantidade", "Valor"],
        horizontal=True,
        key="heat"
    )

    escala = "YlGnBu" if metrica_heat == "Quantidade" else "YlOrRd"

    fig_heat = px.density_heatmap(
        df_filtrado.sort_values("Data"),
        x="Mes_Ano",
        y="NOME_MUNICIPIO",
        z=metrica_heat,
        histfunc="sum",
        color_continuous_scale=escala,
        title=f"Mapa de Calor - {metrica_heat}"
    )

    fig_heat.update_layout(
        xaxis_title="Mês/Ano",
        yaxis_title="Município"
    )

    st.plotly_chart(fig_heat, use_container_width=True)


with tab_estatistica:
    st.subheader("📊 Análise Estatística dos Municípios Selecionados")

    if df_filtrado.empty:
        st.warning("Selecione pelo menos um município.")
        st.stop()

    met_dist = st.radio(
        "Variável analisada:",
        ["Quantidade", "Valor"],
        horizontal=True,
        key="radio_dist"
    )

    col_a, col_b = st.columns(2)

    with col_a:
        ordem = (
            df_filtrado.groupby("NOME_MUNICIPIO")[met_dist]
            .median()
            .sort_values()
            .index
        )

        fig_box = px.box(
            df_filtrado,
            x="NOME_MUNICIPIO",
            y=met_dist,
            color="NOME_MUNICIPIO",
            points="outliers",
            category_orders={"NOME_MUNICIPIO": ordem},
            color_discrete_sequence=px.colors.qualitative.Pastel,
            title=f"Distribuição de {met_dist} por Município"
        )

        fig_box.update_layout(showlegend=False)
        fig_box.update_xaxes(tickangle=-35)
        st.plotly_chart(fig_box, use_container_width=True)

    with col_b:
        fig_scatter = px.scatter(
            df_filtrado,
            x="Quantidade",
            y="Valor",
            color="NOME_MUNICIPIO",
            hover_data=["NOME_MUNICIPIO", "NOME_PROCEDIMENTO", "Mes_Ano"],
            color_discrete_sequence=px.colors.qualitative.Set2,
            title="Relação entre Quantidade e Valor"
        )

        fig_scatter.update_traces(marker=dict(size=9, opacity=0.8))
        st.plotly_chart(fig_scatter, use_container_width=True)

        if len(df_filtrado) > 1:
            correl = df_filtrado[["Quantidade", "Valor"]].corr().iloc[0, 1]
            st.info(f"Coeficiente de Correlação de Pearson: **{correl:.4f}**")

    col_c, col_d = st.columns(2)

    with col_c:
        hist_color = "#2E86AB" if met_dist == "Quantidade" else "#D1495B"

        fig_hist = px.histogram(
            df_filtrado,
            x=met_dist,
            nbins=25,
            title=f"Distribuição Geral de {met_dist}"
        )

        fig_hist.update_traces(
            marker_color=hist_color,
            marker_line_color="white",
            marker_line_width=1
        )

        st.plotly_chart(fig_hist, use_container_width=True)

    with col_d:
        corr = df_filtrado[["Quantidade", "Valor"]].corr()

        fig_corr = px.imshow(
            corr,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="RdBu_r",
            title="Matriz de Correlação"
        )

        st.plotly_chart(fig_corr, use_container_width=True)

    st.markdown("#### Tabela Resumo")

    tabela_resumo = (
        df_filtrado
        .groupby("NOME_MUNICIPIO")[["Quantidade", "Valor"]]
        .agg(["mean", "median", "std", "min", "max"])
        .round(2)
    )

    st.dataframe(tabela_resumo, use_container_width=True)


with tab_rankings:
    st.subheader("🏆 Rankings Gerais")

    df_rank_geral = (
        df.groupby("NOME_MUNICIPIO")[["Quantidade", "Valor"]]
        .sum()
        .reset_index()
    )

    st.markdown("#### 🏥 Top 10 Municípios por Quantidade")

    top10_q = df_rank_geral.sort_values("Quantidade", ascending=False).head(10)

    fig_q = px.bar(
        top10_q.sort_values("Quantidade"),
        x="Quantidade",
        y="NOME_MUNICIPIO",
        orientation="h",
        color="Quantidade",
        color_continuous_scale="Blues",
        text="Quantidade",
        title="🏥 Top 10 Municípios por Quantidade"
    )

    fig_q.update_traces(
        texttemplate="%{text:,.0f}",
        textposition="outside"
    )

    fig_q.update_coloraxes(showscale=False)

    fig_q.update_layout(
        height=600,
        showlegend=False,
        xaxis_title="Quantidade",
        yaxis_title="Município",
        margin=dict(l=180, r=120, t=80, b=60)
    )

    st.plotly_chart(fig_q, use_container_width=True)

    st.markdown("#### 💰 Top 10 Municípios por Valor")

    top10_v = df_rank_geral.sort_values("Valor", ascending=False).head(10)

    fig_v = px.bar(
        top10_v.sort_values("Valor"),
        x="Valor",
        y="NOME_MUNICIPIO",
        orientation="h",
        color="Valor",
        color_continuous_scale="Reds",
        text="Valor",
        title="💰 Top 10 Municípios por Valor"
    )

    fig_v.update_traces(
        texttemplate="R$ %{text:,.0f}",
        textposition="outside"
    )

    fig_v.update_coloraxes(showscale=False)

    fig_v.update_layout(
        height=600,
        showlegend=False,
        xaxis_title="Valor",
        yaxis_title="Município",
        margin=dict(l=180, r=120, t=80, b=60)
    )

    st.plotly_chart(fig_v, use_container_width=True)


with tab_procedimentos:
    st.subheader("🩺 Análise por Procedimentos")

    df_proc = (
        df_filtrado
        .groupby("NOME_PROCEDIMENTO")[["Quantidade", "Valor"]]
        .sum()
        .reset_index()
    )

    st.markdown("#### 🩺 Top 10 Procedimentos por Quantidade")

    top_proc_qtd = df_proc.sort_values("Quantidade", ascending=False).head(10)

    fig_proc_qtd = px.bar(
        top_proc_qtd.sort_values("Quantidade"),
        x="Quantidade",
        y="NOME_PROCEDIMENTO",
        orientation="h",
        color="Quantidade",
        color_continuous_scale="Purples",
        text="Quantidade",
        title="🩺 Top 10 Procedimentos por Quantidade"
    )

    fig_proc_qtd.update_traces(
        texttemplate="%{text:,.0f}",
        textposition="outside"
    )

    fig_proc_qtd.update_coloraxes(showscale=False)

    fig_proc_qtd.update_layout(
        height=650,
        showlegend=False,
        xaxis_title="Quantidade",
        yaxis_title="Procedimento",
        margin=dict(l=300, r=120, t=80, b=60)
    )

    st.plotly_chart(fig_proc_qtd, use_container_width=True)

    st.markdown("#### 💰 Top 10 Procedimentos por Valor")

    top_proc_valor = df_proc.sort_values("Valor", ascending=False).head(10)

    fig_proc_valor = px.bar(
        top_proc_valor.sort_values("Valor"),
        x="Valor",
        y="NOME_PROCEDIMENTO",
        orientation="h",
        color="Valor",
        color_continuous_scale="Oranges",
        text="Valor",
        title="💰 Top 10 Procedimentos por Valor"
    )

    fig_proc_valor.update_traces(
        texttemplate="R$ %{text:,.0f}",
        textposition="outside"
    )

    fig_proc_valor.update_coloraxes(showscale=False)

    fig_proc_valor.update_layout(
        height=650,
        showlegend=False,
        xaxis_title="Valor",
        yaxis_title="Procedimento",
        margin=dict(l=300, r=120, t=80, b=60)
    )

    st.plotly_chart(fig_proc_valor, use_container_width=True)

    st.markdown("#### 📋 Tabela de Procedimentos")

    tabela_proc = df_proc.sort_values("Quantidade", ascending=False)

    st.dataframe(tabela_proc, use_container_width=True)


st.markdown("---")
st.subheader("🔍 Tabela de Dados Detalhada")

st.dataframe(
    df_filtrado.sort_values(["Data", "NOME_MUNICIPIO", "NOME_PROCEDIMENTO"]),
    use_container_width=True
)