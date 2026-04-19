import streamlit as st
import pandas as pd
import json
import base64
import plotly.express as px
import plotly.graph_objects as go
from openai import OpenAI
from datetime import datetime, timedelta
from PIL import Image
import io

# ─────────────────────────────────────────────
# SETUP
# ─────────────────────────────────────────────
st.set_page_config(page_title="🍽️ AI Meal Planner", layout="wide")
client = OpenAI(api_key=st.secrets.get("OPENAI_API_KEY", "DEIN_API_KEY_HIER"))

# Session State
defaults = {
    "meal_plan": {},
    "nutrition_log": [],
    "shopping_list": "",
    "favorites": [],
    "weight_log": [],
    "water_log": [],
    "chat_history": [],
}
for key, val in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = val

# ─────────────────────────────────────────────
# HILFSFUNKTIONEN
# ─────────────────────────────────────────────
def ask_ai(prompt: str) -> str:
    try:
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Du bist ein professioneller Ernährungsberater und Koch. Antworte immer auf Deutsch."},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"❌ Fehler: {str(e)}"


def analyze_food_image(image_bytes: bytes) -> str:
    try:
        b64 = base64.b64encode(image_bytes).decode("utf-8")
        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": "Analysiere dieses Essen auf dem Bild. Erkenne was es ist, schätze die Portionsgröße und berechne: Kalorien, Protein (g), Kohlenhydrate (g), Fett (g). Antworte auf Deutsch und strukturiert."},
                        {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}},
                    ],
                }
            ],
            max_tokens=500,
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"❌ Fehler: {str(e)}"


def generate_meal_plan(calories: int, goal: str, diet: str, days: int) -> dict:
    prompt = f"""
    Erstelle einen {days}-Tage Essensplan:
    - Kalorien: {calories} kcal
    - Ziel: {goal}
    - Ernährungsweise: {diet}

    Antworte NUR mit validem JSON:
    {{
        "tag_1": {{
            "fruehstueck": {{"name": "...", "kalorien": 000, "protein": 00, "kohlenhydrate": 00, "fett": 00}},
            "mittagessen": {{"name": "...", "kalorien": 000, "protein": 00, "kohlenhydrate": 00, "fett": 00}},
            "abendessen": {{"name": "...", "kalorien": 000, "protein": 00, "kohlenhydrate": 00, "fett": 00}},
            "snack": {{"name": "...", "kalorien": 000, "protein": 00, "kohlenhydrate": 00, "fett": 00}}
        }}
    }}
    """
    result = ask_ai(prompt)
    try:
        start = result.find("{")
        end = result.rfind("}") + 1
        return json.loads(result[start:end])
    except Exception:
        return {}


def generate_recipe(meal_name: str, servings: int) -> str:
    return ask_ai(f"""
    Erstelle ein detailliertes Rezept für: {meal_name}
    Portionen: {servings}

    ## Zutaten
    ## Zubereitung
    ## Nährwerte (pro Portion)
    ## Zubereitungszeit
    """)


def generate_recipe_from_ingredients(ingredients: list) -> str:
    return ask_ai(f"Ich habe: {', '.join(ingredients)}. Schlage 3 Rezepte vor mit Zutaten, Zubereitung und Nährwerten.")


def generate_shopping_list(meal_plan: dict) -> str:
    meals = []
    for day, mahlzeiten in meal_plan.items():
        for meal_info in mahlzeiten.values():
            if isinstance(meal_info, dict):
                meals.append(meal_info.get("name", ""))
    return ask_ai(f"""
    Erstelle eine Einkaufsliste für: {chr(10).join(f'- {m}' for m in meals if m)}
    Gruppiere nach: 🥩 Fleisch, 🥦 Gemüse, 🧀 Milchprodukte, 🍞 Getreide, 🥫 Konserven, 🧴 Sonstiges
    Mit Mengenangaben für 1 Person.
    """)


def log_meal(name, calories, protein, carbs, fat):
    st.session_state.nutrition_log.append({
        "datum": datetime.now().strftime("%d.%m.%Y"),
        "uhrzeit": datetime.now().strftime("%H:%M"),
        "mahlzeit": name,
        "kalorien": calories,
        "protein": protein,
        "kohlenhydrate": carbs,
        "fett": fat,
    })

# ─────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────
with st.sidebar:
    st.title("⚙️ Einstellungen")
    st.subheader("Dein Profil")
    daily_calories = st.slider("Tägliche Kalorien (kcal)", 1200, 4000, 2000, 50)
    goal = st.selectbox("Ziel", ["Gewicht halten", "Abnehmen", "Zunehmen / Muskelaufbau"])
    diet_type = st.selectbox("Ernährungsweise", ["Normal", "Vegetarisch", "Vegan", "Low Carb", "Keto", "High Protein"])
    plan_days = st.slider("Tage planen", 1, 7, 7)
    daily_water = st.slider("Wasserziel (Liter)", 1.0, 5.0, 2.5, 0.5)

# ─────────────────────────────────────────────
# TABS
# ─────────────────────────────────────────────
st.title("🍽️ AI Meal Planner")
st.caption("Dein persönlicher KI-gestützter Ernährungsassistent")

tab1, tab2, tab3, tab4, tab5, tab6, tab7, tab8 = st.tabs([
    "📅 Wochenplan",
    "📸 Foto-Analyse",
    "💧 Wasser-Tracker",
    "🔍 Rezept-Finder",
    "🛒 Einkaufsliste",
    "📊 Statistiken",
    "⚖️ Gewicht",
    "⭐ Favoriten",
])

# ─── TAB 1: WOCHENPLAN ───────────────────────
with tab1:
    st.header("📅 KI-Wochenplan")
    st.info(f"**Profil:** {daily_calories} kcal · {goal} · {diet_type} · {plan_days} Tage")

    if st.button("🤖 Plan generieren", type="primary"):
        with st.spinner("KI erstellt deinen Essensplan..."):
            st.session_state.meal_plan = generate_meal_plan(daily_calories, goal, diet_type, plan_days)
        st.success("✅ Essensplan erstellt!")

    if st.session_state.meal_plan:
        for day_key, meals in st.session_state.meal_plan.items():
            day_num = day_key.split("_")[1]
            date = (datetime.now() + timedelta(days=int(day_num) - 1)).strftime("%A, %d.%m.")
            st.subheader(f"📆 Tag {day_num} – {date}")
            cols = st.columns(4)
            meal_labels = {
                "fruehstueck": ("🌅", "Frühstück"),
                "mittagessen": ("☀️", "Mittagessen"),
                "abendessen": ("🌙", "Abendessen"),
                "snack": ("🍎", "Snack"),
            }
            for i, (meal_key, (icon, label)) in enumerate(meal_labels.items()):
                meal = meals.get(meal_key, {})
                if meal and isinstance(meal, dict):
                    with cols[i]:
                        st.markdown(f"**{icon} {label}**")
                        st.markdown(f"🍴 {meal.get('name', '-')}")
                        st.metric("Kalorien", f"{meal.get('kalorien', 0)} kcal")
                        st.caption(f"P: {meal.get('protein', 0)}g · K: {meal.get('kohlenhydrate', 0)}g · F: {meal.get('fett', 0)}g")

                        col_a, col_b = st.columns(2)
                        with col_a:
                            if st.button("📖", key=f"r_{day_key}_{meal_key}", help="Rezept"):
                                with st.spinner("Rezept..."):
                                    st.markdown(generate_recipe(meal.get("name", ""), 1))
                        with col_b:
                            if st.button("⭐", key=f"fav_{day_key}_{meal_key}", help="Favorit"):
                                st.session_state.favorites.append(meal.get("name", ""))
                                st.success("Gespeichert!")
            st.divider()

# ─── TAB 2: FOTO-ANALYSE ─────────────────────
with tab2:
    st.header("📸 Essen per Foto analysieren")
    st.caption("Mach ein Foto von deinem Essen — die KI erkennt es und berechnet die Nährwerte!")

    uploaded = st.file_uploader("Foto hochladen", type=["jpg", "jpeg", "png"])

    if uploaded:
        image = Image.open(uploaded)
        st.image(image, caption="Dein Essen", use_container_width=True)

        if st.button("🤖 Analysieren", type="primary"):
            with st.spinner("KI analysiert dein Essen..."):
                img_bytes = uploaded.getvalue()
                result = analyze_food_image(img_bytes)
            st.markdown(result)

            st.divider()
            st.subheader("📝 Direkt eintragen?")
            with st.form("foto_log"):
                name = st.text_input("Mahlzeit Name")
                col1, col2, col3, col4 = st.columns(4)
                with col1:
                    cals = st.number_input("Kalorien", 0, 5000, 0)
                with col2:
                    prot = st.number_input("Protein (g)", 0.0, 300.0, 0.0)
                with col3:
                    carbs = st.number_input("Kohlenhydrate (g)", 0.0, 500.0, 0.0)
                with col4:
                    fat = st.number_input("Fett (g)", 0.0, 200.0, 0.0)
                if st.form_submit_button("✅ Eintragen"):
                    log_meal(name, cals, prot, carbs, fat)
                    st.success("Eingetragen!")

# ─── TAB 3: WASSER-TRACKER ───────────────────
with tab3:
    st.header("💧 Wasser-Tracker")

    today = datetime.now().strftime("%d.%m.%Y")
    today_water = sum(
        e["menge"] for e in st.session_state.water_log if e["datum"] == today
    )

    # Fortschritt
    water_progress = min(today_water / daily_water, 1.0)
    st.metric("Heute getrunken", f"{today_water:.1f} L", f"Ziel: {daily_water} L")
    st.progress(water_progress, text=f"{int(water_progress * 100)}% des Tagesziels")

    if today_water >= daily_water:
        st.success("🎉 Tagesziel erreicht! Super gemacht!")
    else:
        remaining = daily_water - today_water
        st.info(f"💧 Noch {remaining:.1f} L bis zum Ziel!")

    st.divider()
    st.subheader("➕ Wasser hinzufügen")
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        if st.button("🥤 0.2 L", use_container_width=True):
            st.session_state.water_log.append({"datum": today, "menge": 0.2})
            st.rerun()
    with col2:
        if st.button("🥤 0.3 L", use_container_width=True):
            st.session_state.water_log.append({"datum": today, "menge": 0.3})
            st.rerun()
    with col3:
        if st.button("🍶 0.5 L", use_container_width=True):
            st.session_state.water_log.append({"datum": today, "menge": 0.5})
            st.rerun()
    with col4:
        if st.button("🍾 1.0 L", use_container_width=True):
            st.session_state.water_log.append({"datum": today, "menge": 1.0})
            st.rerun()

    # Wochenverlauf
    if st.session_state.water_log:
        st.divider()
        st.subheader("📈 Wochenverlauf")
        df_water = pd.DataFrame(st.session_state.water_log)
        df_grouped = df_water.groupby("datum")["menge"].sum().reset_index()
        fig = px.bar(df_grouped, x="datum", y="menge", title="Wasseraufnahme pro Tag",
                     labels={"menge": "Liter", "datum": "Datum"}, color_discrete_sequence=["#4FC3F7"])
        fig.add_hline(y=daily_water, line_dash="dash", line_color="red", annotation_text="Ziel")
        st.plotly_chart(fig, use_container_width=True)

# ─── TAB 4: REZEPT-FINDER ────────────────────
with tab4:
    st.header("🔍 Rezepte aus deinen Zutaten")

    ingredients_input = st.text_area("Zutaten (eine pro Zeile)", placeholder="Hähnchenbrust\nBroccoli\nReis", height=150)

    col1, col2 = st.columns(2)
    with col1:
        if st.button("🤖 Rezepte finden", type="primary", use_container_width=True) and ingredients_input:
            ingredients = [i.strip() for i in ingredients_input.replace(",", "\n").split("\n") if i.strip()]
            with st.spinner("KI sucht Rezepte..."):
                st.markdown(generate_recipe_from_ingredients(ingredients))
    with col2:
        specific_meal = st.text_input("Spezifisches Gericht:", placeholder="z.B. Pasta Carbonara")
        if st.button("📖 Rezept erstellen", use_container_width=True) and specific_meal:
            with st.spinner("Rezept wird erstellt..."):
                result = generate_recipe(specific_meal, 2)
            st.markdown(result)
            if st.button("⭐ Als Favorit speichern"):
                st.session_state.favorites.append(specific_meal)
                st.success("Gespeichert!")

# ─── TAB 5: EINKAUFSLISTE ────────────────────
with tab5:
    st.header("🛒 Einkaufsliste")
    if not st.session_state.meal_plan:
        st.warning("⚠️ Erstelle zuerst einen Wochenplan!")
    else:
        if st.button("🤖 Liste generieren", type="primary"):
            with st.spinner("Einkaufsliste wird erstellt..."):
                st.session_state.shopping_list = generate_shopping_list(st.session_state.meal_plan)
            st.success("✅ Fertig!")

        if st.session_state.shopping_list:
            st.markdown(st.session_state.shopping_list)
            st.download_button("⬇️ Als .txt herunterladen", data=st.session_state.shopping_list,
                               file_name="einkaufsliste.txt", mime="text/plain")

# ─── TAB 6: STATISTIKEN ──────────────────────
with tab6:
    st.header("📊 Wochenstatistiken")

    if not st.session_state.nutrition_log:
        st.info("Noch keine Daten! Trage zuerst Mahlzeiten im Ernährungs-Tracker ein.")
    else:
        df = pd.DataFrame(st.session_state.nutrition_log)
        df_grouped = df.groupby("datum")[["kalorien", "protein", "kohlenhydrate", "fett"]].sum().reset_index()

        # Kalorien Verlauf
        fig1 = px.line(df_grouped, x="datum", y="kalorien", title="🔥 Kalorien pro Tag",
                       markers=True, color_discrete_sequence=["#FF6B6B"])
        fig1.add_hline(y=daily_calories, line_dash="dash", line_color="green", annotation_text="Ziel")
        st.plotly_chart(fig1, use_container_width=True)

        col1, col2 = st.columns(2)
        with col1:
            # Makros Durchschnitt
            avg_protein = df_grouped["protein"].mean()
            avg_carbs = df_grouped["kohlenhydrate"].mean()
            avg_fat = df_grouped["fett"].mean()
            fig2 = go.Figure(data=[go.Pie(
                labels=["Protein", "Kohlenhydrate", "Fett"],
                values=[avg_protein, avg_carbs, avg_fat],
                hole=0.4,
                marker_colors=["#FF6B6B", "#4FC3F7", "#FFD54F"]
            )])
            fig2.update_layout(title="🥗 Makro-Verteilung (Durchschnitt)")
            st.plotly_chart(fig2, use_container_width=True)

        with col2:
            # Makros Balken
            fig3 = px.bar(df_grouped, x="datum", y=["protein", "kohlenhydrate", "fett"],
                          title="💪 Makros pro Tag", barmode="stack",
                          color_discrete_sequence=["#FF6B6B", "#4FC3F7", "#FFD54F"])
            st.plotly_chart(fig3, use_container_width=True)

        st.divider()
        st.subheader("📋 Komplettes Protokoll")
        st.dataframe(df, use_container_width=True, hide_index=True)
        if st.button("🗑️ Protokoll löschen"):
            st.session_state.nutrition_log = []
            st.rerun()

# ─── TAB 6.5: ERNÄHRUNGS-TRACKER (versteckt in Tab 6) ───
        st.divider()
        st.subheader("➕ Mahlzeit eintragen")
        with st.form("log_form_stats"):
            col1, col2 = st.columns(2)
            with col1:
                meal_name = st.text_input("Mahlzeit")
                meal_calories = st.number_input("Kalorien", 0, 5000, 0)
            with col2:
                meal_protein = st.number_input("Protein (g)", 0.0, 300.0, 0.0)
                meal_carbs = st.number_input("Kohlenhydrate (g)", 0.0, 500.0, 0.0)
                meal_fat = st.number_input("Fett (g)", 0.0, 200.0, 0.0)
            if st.form_submit_button("✅ Eintragen"):
                log_meal(meal_name, meal_calories, meal_protein, meal_carbs, meal_fat)
                st.success("Eingetragen!")
                st.rerun()
    
    if not st.session_state.nutrition_log:
        st.divider()
        st.subheader("➕ Erste Mahlzeit eintragen")
        with st.form("log_form_empty"):
            col1, col2 = st.columns(2)
            with col1:
                meal_name = st.text_input("Mahlzeit")
                meal_calories = st.number_input("Kalorien", 0, 5000, 0)
            with col2:
                meal_protein = st.number_input("Protein (g)", 0.0, 300.0, 0.0)
                meal_carbs = st.number_input("Kohlenhydrate (g)", 0.0, 500.0, 0.0)
                meal_fat = st.number_input("Fett (g)", 0.0, 200.0, 0.0)
            if st.form_submit_button("✅ Eintragen"):
                log_meal(meal_name, meal_calories, meal_protein, meal_carbs, meal_fat)
                st.success("Eingetragen!")
                st.rerun()

# ─── TAB 7: GEWICHT ──────────────────────────
with tab7:
    st.header("⚖️ Gewicht tracken")

    col1, col2 = st.columns(2)
    with col1:
        weight_date = st.date_input("Datum", datetime.now())
        weight_value = st.number_input("Gewicht (kg)", 30.0, 300.0, 75.0, 0.1)
        if st.button("➕ Eintragen", type="primary"):
            st.session_state.weight_log.append({
                "datum": weight_date.strftime("%d.%m.%Y"),
                "gewicht": weight_value,
            })
            st.success(f"✅ {weight_value} kg eingetragen!")

    with col2:
        if st.session_state.weight_log:
            df_weight = pd.DataFrame(st.session_state.weight_log)
            start_weight = df_weight["gewicht"].iloc[0]
            current_weight = df_weight["gewicht"].iloc[-1]
            diff = current_weight - start_weight
            st.metric("Aktuelles Gewicht", f"{current_weight} kg", f"{diff:+.1f} kg seit Start")

    if st.session_state.weight_log:
        df_weight = pd.DataFrame(st.session_state.weight_log)
        fig = px.line(df_weight, x="datum", y="gewicht", title="⚖️ Gewichtsverlauf",
                      markers=True, color_discrete_sequence=["#FF6B6B"])
        fig.update_layout(yaxis_title="Gewicht (kg)", xaxis_title="Datum")
        st.plotly_chart(fig, use_container_width=True)

        if st.button("🗑️ Gewichtsdaten löschen"):
            st.session_state.weight_log = []
            st.rerun()

# ─── TAB 8: FAVORITEN ────────────────────────
with tab8:
    st.header("⭐ Meine Lieblingsrezepte")

    if not st.session_state.favorites:
        st.info("Noch keine Favoriten! Speichere Rezepte über den ⭐ Button im Wochenplan oder Rezept-Finder.")
    else:
        for i, fav in enumerate(st.session_state.favorites):
            col1, col2, col3 = st.columns([3, 1, 1])
            with col1:
                st.markdown(f"⭐ **{fav}**")
            with col2:
                if st.button("📖 Rezept", key=f"fav_recipe_{i}"):
                    with st.spinner("Rezept wird geladen..."):
                        st.markdown(generate_recipe(fav, 1))
            with col3:
                if st.button("🗑️ Löschen", key=f"fav_del_{i}"):
                    st.session_state.favorites.pop(i)
                    st.rerun()
