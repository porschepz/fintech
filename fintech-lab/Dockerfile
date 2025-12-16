# Use Official Python 3.10 Slim as base

FROM python:3.10-slim

# Work directory inside the container

WORKDIR /workspace

# Install system dependencies (Fixed Java version)

RUN apt-get update && apt-get install -y \
    default-jre-headless \
    build-essential \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Set Environment Variables

ENV JAVA_HOME="/usr/lib/jvm/default-java"

ENV SPARK_HOME="/usr/local/lib/python3.10/site-packages/pyspark"

ENV PATH=$PATH:$JAVA_HOME/bin

# Install Python Libraries (Added Ollama support)

RUN pip install --no-cache-dir \
    jupyterlab \
    pandas \
    polars \
    numpy \
    matplotlib \
    seaborn \
    scikit-learn \
    statsmodels \
    # Big Data
    pyspark \
    # AI & GenAI (OLLAMA FOCUSED)
    langchain \
    langchain-ollama \
    langchain-community \
    langgraph \
    chromadb \
    sentence-transformers \
    # Algo Trading
    backtrader \
    yfinance \
    plotly \
    # Blockchain
    web3 \
    eth-account \
    # API & Security
    fastapi \
    uvicorn \
    pydantic \
    python-multipart \
    pyjwt \
    passlib \
    # Graph & Fairness
    networkx \
    aif360 \
    fairlearn \
    torch \
    torchvision

EXPOSE 8888 8000

# Start JupyterLab

CMD ["jupyter", "lab", "--ip=0.0.0.0", "--allow-root", "--no-browser", "--NotebookApp.token='fintech2025'"]