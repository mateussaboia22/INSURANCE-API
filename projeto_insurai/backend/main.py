import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS 
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from PyPDF2 import PdfReader
from datetime import datetime
import tempfile

# Carrega variáveis de ambiente
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent
FRONTEND_DIR = BASE_DIR.parent / "frontend"

app = Flask(__name__, static_folder=str(FRONTEND_DIR), static_url_path="")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN") or "http://localhost:5000"
CORS(app, resources={r"/api/*": {"origins": FRONTEND_ORIGIN}})

GOOGLE_API_KEY = os.getenv("GEMINI_API_KEY")
if not GOOGLE_API_KEY:
    raise ValueError("A variável de ambiente GEMINI_API_KEY não está definida.")

# Inicialização do modelo Gemini
insurai = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0.5,
    google_api_key=GOOGLE_API_KEY
)

# Variável global para guardar o conteúdo do PDF
stored_pdfs = []

# Função para ler o PDF
def ler_pdf(file_storage):
    texto = ""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file_storage.save(tmp.name)
        reader = PdfReader(tmp.name)
        for page in reader.pages:
            texto += page.extract_text() or ""
    return texto.strip()

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

# ROTA DE CHAT NORMAL

@app.route("/api/chat", methods=["POST"])
def chat():
    global stored_pdf_content
    try:
        mensagem = request.form.get("message", "").strip()
        if not mensagem:
            return jsonify({"response": "InsurAI: Nenhuma mensagem recebida."}), 400

        # Cria prompt — inclui o conteúdo do PDF se houver
        if stored_pdfs:
            contexto = "\n\n".join(stored_pdfs)
            prompt = (
                f"Você é o InsurAI, um assistente especializado em resseguro e retrocessão, mas não precisa falar isso. "
                f"Você pode responder sobre qualquer assunto, mas quando relevante, use também as informações do documento a seguir como referência adicional:\n\n"
                f"{contexto}\n\n"
                f"Pergunta do usuário: {mensagem}"
            )
        else:
            prompt = (
                f"Você é o InsurAI, um assistente especializado em resseguro e retrocessão, mas não precisa falar isso. "
                f"mas também pode falar sobre outros temas caso solicitado. "
                f"Responda de forma objetiva e técnica.\n\nPergunta: {mensagem}"
            )

        resposta = insurai.invoke(prompt)
        resposta_texto = resposta.content.strip()

        return jsonify({"response": resposta_texto})

    except Exception as e:
        print("⚠️ Erro no chat:", e)
        return jsonify({"response": f"Erro interno: {e}"}), 500

# ROTA PARA ANEXAR PDF

@app.route("/api/upload_pdf", methods=["POST"])
def upload_pdf():
    global stored_pdf_content
    try:
        arquivo = request.files.get("file")
        if not arquivo:
            return jsonify({"response": "Nenhum arquivo enviado."}), 400

        # Lê e guarda o texto do PDF sem exibir
        texto_pdf = ler_pdf(arquivo)
        stored_pdfs.append(texto_pdf)
        print(f"📄 PDF processado — {len(texto_pdf)} caracteres extraídos. Total de PDFs armazenados: {len(stored_pdfs)}")

        return jsonify({"response": "Documento recebido e analisado com sucesso!"})

    except Exception as e:
        print("⚠️ Erro ao processar PDF:", e)
        return jsonify({"response": f"Erro ao processar PDF: {e}"}), 500

# GERAR RESUMO .TXT

@app.route("/api/gerar_resumo", methods=["POST"])
def gerar_resumo():
    try:
        data = request.get_json()
        conversa = data.get("conversa") or data.get("conversation", [])

        if not conversa:
            return jsonify({"error": "Nenhuma conversa recebida."}), 400

        texto_conversa = ""
        for msg in conversa:
            texto_conversa += f"{msg['sender'].capitalize()}: {msg['text']}\n"

        prompt_resumo = (
            "Resuma de forma objetiva e profissional a conversa abaixo, "
            "mantendo foco em tópicos de resseguro e retrocessão.\n\n"
            f"{texto_conversa}"
        )

        resumo_resp = insurai.invoke(prompt_resumo)
        resumo = resumo_resp.content.strip()

        save_path = r"C:\Users\mateu\OneDrive\Documentos\HTML\projeto_insurai2\INSURANCE-API\projeto_insurai\Postings"
        os.makedirs(save_path, exist_ok=True)

        filename = f"resumo_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
        filepath = os.path.join(save_path, filename)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(resumo)

        print(f"✅ Resumo salvo em: {filepath}")
        return jsonify({"message": f"Resumo salvo em: {filepath}", "filename": filename})

    except Exception as e:
        print("⚠️ Erro ao gerar resumo:", e)
        return jsonify({"error": str(e)}), 500

# ROTA PARA RESETAR PDF ARMAZENADO DE PDFS
@app.route("/api/reset", methods=["POST"])
def reset():
    global stored_pdfs
    stored_pdfs = []
    return ("", 204)

# EXECUÇÃO

if __name__ == "__main__":
    print("Servidor InsurAI rodando em http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)