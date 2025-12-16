import streamlit as st
import requests
import matplotlib.pyplot as plt

BACKEND_URL = "http://backend:8000"  # inside Docker
BACKEND_URL_HOST = "http://localhost:8000"  # for local browser

st.set_page_config(page_title="FinTime Lab", layout="wide")
st.title("Financial Time Series Lab – Model + LLM Explainer")
st.sidebar.header("Input features")

log_ret = st.sidebar.number_input("Today's log return", value=0.001, format="%.5f")

ma_5   = st.sidebar.number_input("5-day MA price", value=180.0, format="%.2f")

ma_20  = st.sidebar.number_input("20-day MA price", value=178.0, format="%.2f")


if st.sidebar.button("Predict and Explain"):
    with st.spinner("Calling model..."):
        pred_res = requests.post(
            f"{BACKEND_URL_HOST}/predict",
            json={"log_ret": log_ret, "ma_5": ma_5, "ma_20": ma_20},
            timeout=30,
        )
        pred_res.raise_for_status()
        pred = pred_res.json()["prediction"]
    st.subheader("Model Output")
    st.write(f"Predicted next-day log return: ")
    with st.spinner("Asking LLM for explanation..."):
        explain_res = requests.post(
            f"{BACKEND_URL_HOST}/explain",
            json={
                "log_ret": log_ret,
                "ma_5": ma_5,
                "ma_20": ma_20,
                "prediction": pred,
            },
            timeout=60,
        )
        explain_res.raise_for_status()
        explanation = explain_res.json()["explanation"]
    st.subheader("LLM Explanation")
    st.markdown(explanation)
    st.subheader("Prediction vs Baseline")

    fig, ax = plt.subplots()
    ax.bar(["baseline (0)", "predicted"], [0.0, pred])
    ax.axhline(0, linestyle="--")
    ax.set_ylabel("Next-day log return")
    st.pyplot(fig)
