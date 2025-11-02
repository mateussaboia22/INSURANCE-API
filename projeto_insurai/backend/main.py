import os
from flask import Flask, request, jsonify
from flask_cors import CORS 
from langchain_google_genai import ChatGoogleGenerativeAI
from PyPDF2 import PdfReader
import tempfile

# CONFIGURAÇÃO GERAL 
app = Flask(__name__)

# Config front-end 
CORS(app, resources={r"/api/*": {"origins": "http://localhost:5500"}})

GOOGLE_API_KEY = os.getenv("GEMINI_API_KEY")
if not GOOGLE_API_KEY:
    
    raise ValueError("A variável de ambiente GEMINI_API_KEY não está definida.")

# Inicialização do modelo Gemini
insurai = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    temperature=0.5,
    google_api_key=GOOGLE_API_KEY
)

# Leirtor de PDF
def ler_pdf(file_storage):
    """Extrai texto de um arquivo PDF enviado pelo usuário."""
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file_storage.save(tmp.name)
        reader = PdfReader(tmp.name)
        texto = ""
        for pagina in reader.pages:
            texto += pagina.extract_text() or ""
        return texto.strip()

# Contestualização da rota de chat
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
            # Garante que o arquivo seja fechado após o uso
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
        # Retorna erro 500 em caso de falha de processamento
        return jsonify({"response": f"InsurAI: Ocorreu um erro interno ({e})."}), 500


# execução do servidor
if __name__ == "__main__":
    print("Servidor InsurAI rodando em http://localhost:5000")
    app.run(host="0.0.0.0", port=5000, debug=True)
