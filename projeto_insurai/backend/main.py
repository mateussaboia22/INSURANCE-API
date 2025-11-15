import os
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS 
from pathlib import Path
from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from PyPDF2 import PdfReader
from datetime import datetime
import tempfile
from PIL import Image
import pytesseract
import io
import fitz  # PyMuPDF

pytesseract.pytesseract.tesseract_cmd = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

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
    """
    Lê um arquivo PDF (pode ser texto embutido ou scan/imagem).
    - Primeiro tenta extrair texto com PyPDF2 (se houver),
      senão renderiza cada página com PyMuPDF e faz OCR com pytesseract.
    Retorna o texto concatenado.
    """
    texto = ""

    # salva temporariamente o upload
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        file_storage.save(tmp.name)
        tmp_path = tmp.name

    try:
        # 1) Tenta abrir com PyMuPDF para renderizar páginas (mais robusto)
        doc = fitz.open(tmp_path)
        for page_index in range(len(doc)):
            page = doc.load_page(page_index)

            # 1a) tenta extrair texto nativo primeiro (rápido)
            page_text = page.get_text().strip()
            if page_text:
                texto += page_text + "\n\n"
                continue

            # 1b) se não há texto nativo, renderiza a página como imagem e faz OCR
            zoom = 2  # aumenta resolução para melhorar OCR (2 == 200% / DPI ~ 144)
            mat = fitz.Matrix(zoom, zoom)
            pix = page.get_pixmap(matrix=mat, alpha=False)
            img_bytes = pix.tobytes()  # PNG by default

            # converte bytes para PIL Image
            image = Image.open(io.BytesIO(img_bytes))
            ocr_text = pytesseract.image_to_string(image, lang='por')  # ajustar idioma se necessário
            texto += ocr_text + "\n\n"

        doc.close()
        return texto.strip()

    except Exception as e:
        # fallback: tenta leitura simples pelo PyPDF2 (se você mantiver PdfReader importado)
        try:
            from PyPDF2 import PdfReader
            reader = PdfReader(tmp_path)
            for p in reader.pages:
                t = p.extract_text() or ""
                texto += t + "\n\n"
            return texto.strip()
        except Exception as e2:
            # retorna erro razoável para o log
            raise RuntimeError(f"Erro ao processar PDF: {e} | fallback erro: {e2}")
    finally:
        # tenta remover o arquivo temporário (silencioso)
        try:
            os.remove(tmp_path)
        except Exception:
            pass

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
            "Você vai gerar um resumo em Markdown LIMPO e PROFISSIONAL. "
            "USE EXATAMENTE o seguinte formato Markdown, sem mudar o estilo:\n\n"
            "## Título Principal\n"
            "Texto introdutório em parágrafo.\n\n"
            "### Subtítulo\n"
            "- Item 1\n"
            "- Item 2\n"
            "- Item 3\n\n"
            "### Outro Subtítulo\n"
            "- Item 1\n"
            "- Item 2\n\n"
            "IMPORTANTE:\n"
            "- Nunca use '*'\n"
            "- Nunca use '**' para listas\n"
            "- Use APENAS '-' para listas\n"
            "- Nunca coloque ':' após o item de lista\n"
            "- Não coloque listas com quebra errada\n"
            "- Não misture estilos\n\n"
            "Agora gere o resumo da conversa abaixo seguindo esse padrão ESTRITO:\n\n"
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