import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS 
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from PyPDF2 import PdfReader
from datetime import datetime
import tempfile

# Carrega variáveis de ambiente do arquivo .env, se disponível.
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

# CONFIGURAÇÃO GERAL 
app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")

# Config front-end (permitindo customização via variável de ambiente)
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN") or "http://localhost:5000"
CORS(app, resources={r"/api/*": {"origins": FRONTEND_ORIGIN}})

GOOGLE_API_KEY = os.getenv("GEMINI_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("A variável de ambiente GEMINI_API_KEY não está definida.")

# Inicialização do modelo Gemini 2.5
insurai = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0.5,
    google_api_key=GOOGLE_API_KEY
)

# Leitor de PDF
def ler_pdf(file_storage):
    """Extrai texto de um arquivo PDF enviado pelo usuário."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file_storage.save(tmp.name)
        reader = PdfReader(tmp.name)
        texto = ""
        for pagina in reader.pages:
            texto += pagina.extract_text() or ""
        return texto.strip()

@app.route("/")
def index():
    """Entrega a interface do InsurAI."""
    return send_from_directory(app.static_folder, "index.html")

# ROTA DE CHAT
@app.route("/api/chat", methods=["POST"])
def chat():
    try:
        mensagem = request.form.get("message", "").strip()
        arquivo = request.files.get("file")

        if not mensagem and not arquivo:
            return jsonify({"response": "InsurAI: Nenhuma mensagem recebida."}), 400

        # Se houver PDF, lê o conteúdo e adiciona ao contexto
        contexto = ""
        if arquivo:
            contexto = ler_pdf(arquivo)
            prompt = (
                f"Você é o InsurAI, um assistente especializado em resseguro e retrocessão, e está analisando um documento.\n\n"
                f"Documento recebido:\n{contexto}\n\n"
                f"Sua tarefa: {mensagem}"
            )
        else:
            prompt = (
                f"Você é o InsurAI, um assistente especializado em resseguro e retrocessão. Responda de forma profissional e concisa.\n\n"
                f"Sua pergunta: {mensagem}"
            )

        print(f"Usuário: {mensagem}")

        # Chama a API do Gemini
        resposta = insurai.invoke(prompt)

        resposta_texto = resposta.content.strip()
        print(f"InsurAI: {resposta_texto[:200]}...")  # loga só o início da resposta

        return jsonify({"response": resposta_texto})

    except Exception as e:
        print("⚠️ Erro no InsurAI:", e)
        return jsonify({"response": f"InsurAI: Ocorreu um erro interno ({e})."}), 500


# NOVA ROTA - GERAR RESUMO E SALVAR .TXT
@app.route("/api/gerar_resumo", methods=["POST"])
def gerar_resumo():
    try:
        data = request.get_json()
        conversa = data.get("conversa", [])

        if not conversa:
            return jsonify({"error": "Nenhuma conversa recebida."}), 400

        # Monta o texto da conversa
        texto_conversa = ""
        for msg in conversa:
            texto_conversa += f"{msg['sender'].capitalize()}: {msg['text']}\n"

        # Gera o resumo com o Gemini
        prompt_resumo = (
            "Resuma de forma objetiva e profissional a conversa abaixo, "
            "mantendo foco em tópicos de resseguro, retrocessão ou contexto técnico.\n\n"
            f"{texto_conversa}"
        )

        resumo_resp = insurai.invoke(prompt_resumo)
        resumo = resumo_resp.content.strip()

        # Caminho da pasta onde será salvo
        save_path = r"C:\Users\mateu\OneDrive\Documentos\HTML\projeto_insurai2\INSURANCE-API\projeto_insurai\Postings"
        os.makedirs(save_path, exist_ok=True)

        # Cria nome de arquivo com data e hora
        filename = f"resumo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = os.path.join(save_path, filename)

        # Salva o resumo em arquivo
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(resumo)

        print(f"✅ Resumo salvo em: {filepath}")
        return jsonify({"message": f"Resumo salvo em: {filepath}", "filename": filename})

    except Exception as e:
        print("⚠️ Erro ao gerar resumo:", e)
        return jsonify({"error": str(e)}), 500

# EXECUÇÃO DO SERVIDOR
if __name__ == "__main__":
    print("Servidor InsurAI rodando em http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)