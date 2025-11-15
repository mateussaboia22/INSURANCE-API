# InsurAI – Setup e Execução (Windows)

Projeto com **backend em Python (Flask)** e **frontend estático**.

## Pré-requisitos
- Python 3.10+ instalado
- Chave de API do **Google Gemini** (`GEMINI_API_KEY`)

## 1) Variáveis de ambiente
Copie o modelo e preencha sua chave:

```bat
copy .env.example .env
```

Edite o arquivo `.env` e informe:
```env
GEMINI_API_KEY=COLOQUE_SUA_CHAVE_AQUI
# Opcional: origem do front caso rode separado
FRONTEND_ORIGIN=http://localhost:5000
```

## 2) Ambiente virtual (na pasta `backend/`)
Crie e ative o ambiente virtual:

```bat
# na pasta backend/
python -m venv .venv
.venv\Scripts\activate
```

(Se precisar instalar dependências:)
```bat
pip install -U flask flask-cors python-dotenv langchain-google-genai PyPDF2 pytesseract pillow pymupdf
```

## 3) Executando o servidor (ainda em `backend/`)
```bat
# ainda na pasta backend/
python main.py
```

Acesse: **http://localhost:5000**

## Estrutura recomendada
```
projeto_insurai/
  frontend/
    index.html
    css_externo.css
    InsurAI_logo.png
  backend/
    main.py
    .env
    .env.example
```
