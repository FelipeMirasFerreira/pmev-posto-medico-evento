"""
Servidor da interface web do PMEV.

Uso:
    python web.py                 -> http://127.0.0.1:5000
    python web.py --porta 8080

Usa o mesmo banco (data/posto_medico.db) e o mesmo servico da CLI.
"""

import argparse
import os

from app.servicos import PostoMedico
from app.web import criar_app

CAMINHO_DB = os.path.join("data", "posto_medico.db")


def main():
    parser = argparse.ArgumentParser(description="PMEV - interface web")
    parser.add_argument("--porta", type=int, default=5000)
    parser.add_argument("--leitos", type=int, default=4)
    args = parser.parse_args()

    posto = PostoMedico(CAMINHO_DB, qtd_leitos=args.leitos)
    app = criar_app(posto)
    print(f"PMEV rodando em http://127.0.0.1:{args.porta}")
    app.run(host="127.0.0.1", port=args.porta, debug=False)


if __name__ == "__main__":
    main()
