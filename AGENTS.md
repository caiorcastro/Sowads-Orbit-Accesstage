## Revisão anatômica de imagens editoriais

Ao criar, editar ou substituir imagens editoriais, inclua a verificação do corpo inteiro no prompt e siga [.codex/agents/revisor_visual.toml](.codex/agents/revisor_visual.toml) em cada versão antes de aprovar. Examine os pixels da arte e dos recortes. Revise todas as pessoas, inclusive figurantes, reflexos e mãos isoladas. Registre por pessoa rosto, olhos, nariz, boca, cabelo, corpo, braços, mãos, pernas e pés. Justifique áreas ocultas e respeite a linguagem visual do projeto. Dúvida ou erro visível impede a aprovação até nova revisão. Não atribua nota com base apenas no prompt.

Valide o registro com `python3 .codex/revisao_anatomica.py parecer.json`. Para imagens sem pessoas, documente a ausência no campo conjunto e use total zero e pessoas como lista vazia. O comando confere o registro, sem avaliar os pixels. Estas instruções não autorizam geração paga, alteração de peças já aprovadas ou publicação.
