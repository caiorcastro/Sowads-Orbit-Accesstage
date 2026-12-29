"""Valida o registro do revisor. Nunca infere anatomia a partir de texto ou pixels."""
import json
from pathlib import Path
import sys

REGIOES = ('rosto', 'olhos', 'nariz', 'boca', 'cabelo', 'corpo', 'bracos', 'maos', 'pernas_pes')


def evidencia(texto, contexto, permitir_oculto=False):
    if isinstance(texto, str):
        estado, _, motivo = texto.partition('|')
        estados = ('ok', 'oculto') if permitir_oculto else ('ok',)
        if estado.strip() in estados and motivo.strip():
            return estado.strip()
    raise ValueError(f'{contexto} sem evidência conclusiva')


def conferir_anatomia(registro):
    if not isinstance(registro, dict):
        raise ValueError('Falta a revisão anatômica')
    total, pessoas = registro.get('total'), registro.get('pessoas')
    if type(total) is not int or not isinstance(pessoas, list) or total != len(pessoas):
        raise ValueError('Contagem de pessoas inconsistente')
    evidencia(registro.get('conjunto'), 'Conjunto')
    vistos = set()
    for pessoa in pessoas:
        if not isinstance(pessoa, dict) or set(pessoa) != {'id', *REGIOES}:
            raise ValueError('Regiões anatômicas incompletas ou inesperadas')
        nome = pessoa['id']
        if not isinstance(nome, str) or not nome.strip() or nome.strip().casefold() in vistos:
            raise ValueError('Identificação de pessoa ausente ou duplicada')
        vistos.add(nome.strip().casefold())
        estados = [evidencia(pessoa[k], f'{nome} / {k}', True) for k in REGIOES]
        if 'ok' not in estados:
            raise ValueError(f'{nome} sem região observável')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Informe o caminho do parecer JSON')
    dados = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
    for chave in ('anatomia', 'anatomy'):
        if chave in dados:
            dados = dados[chave]
            break
    conferir_anatomia(dados)
    print('Registro anatômico completo, sem bloqueio declarado.')
