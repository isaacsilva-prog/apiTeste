# main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import json
import re
from pathlib import Path
from typing import List, Dict, Any

app = FastAPI(title="API de usuários (por CPF)")

# CORS (ajuste origins conforme necessário)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

DATA_FILE = Path(__file__).parent / "dados.js"  # ou "dados.json" se preferir

def normalize_cpf(cpf: str) -> str:
    """Remove tudo que não for dígito e retorna string de dígitos."""
    return re.sub(r"\D", "", cpf or "")

def load_data() -> List[Dict[str, Any]]:
    """
    Tenta carregar dados de 'dados.js' ou 'dados.json'.
    Suporta:
      - arquivo JSON puro (ex: dados.json ou dados.js contendo apenas um array JSON)
      - arquivo JS que faz `module.exports = [...]` ou `const dados = [...]`
    """
    if not DATA_FILE.exists():
        raise FileNotFoundError(f"{DATA_FILE} não encontrado")

    text = DATA_FILE.read_text(encoding="utf-8").strip()

    # 1) Tenta parsear como JSON diretamente
    try:
        data = json.loads(text)
        return data if isinstance(data, list) else []
    except Exception:
        pass

    # 2) Tenta extrair array JSON de um arquivo JS (procura o primeiro '[' que inicia um array)
    first_bracket = text.find("[")
    last_bracket = text.rfind("]")
    if first_bracket != -1 and last_bracket != -1 and last_bracket > first_bracket:
        possible_json = text[first_bracket:last_bracket+1]
        try:
            data = json.loads(possible_json)
            return data if isinstance(data, list) else []
        except Exception:
            pass

    # 3) tenta remover `module.exports =` ou `const dados =` e parsear o restante
    cleaned = re.sub(r"module\.exports\s*=\s*", "", text, flags=re.IGNORECASE)
    cleaned = re.sub(r"const\s+\w+\s*=\s*", "", cleaned)
    cleaned = cleaned.strip().rstrip(";")
    try:
        data = json.loads(cleaned)
        return data if isinstance(data, list) else []
    except Exception:
        pass

    # Não foi possível parsear
    raise ValueError("Não foi possível interpretar o conteúdo de dados.js como JSON.")

# Carrega uma vez ao iniciar
try:
    USERS = load_data()
except Exception as e:
    # Se quiser, log para console (no real use, fazer log apropriado)
    print("Erro ao carregar dados:", e)
    USERS = []

# Pré-normaliza cpfs dentro da lista para acelerar buscas
for u in USERS:
    if "cpf" in u:
        u["_cpf_digits"] = normalize_cpf(u["cpf"])
    else:
        u["_cpf_digits"] = ""

@app.get("/users", response_model=List[Dict[str, Any]])
async def list_users():
    """Retorna todos os usuários (atenção a dados sensíveis em produção)."""
    return USERS

@app.get("/users/{cpf}")
async def get_user_by_cpf(cpf: str):
    """
    Busca usuário pelo CPF (pode enviar formatado: 111.222.333-44 ou só dígitos).
    Retorna 404 se não encontrado.
    """
    cpf_digits = normalize_cpf(cpf)
    for user in USERS:
        if user.get("_cpf_digits") == cpf_digits:
            # não devolver campo auxiliar
            user_clean = {k: v for k, v in user.items() if k != "_cpf_digits"}
            return user_clean
    raise HTTPException(status_code=404, detail="Usuário não encontrado")

# Rota de healthcheck rápida
@app.get("/health")
async def health():
    return {"status": "ok", "users_loaded": len(USERS)}
