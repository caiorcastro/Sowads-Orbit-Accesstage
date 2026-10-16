"""Small executable-workflow skill catalog; no external generators are invoked."""
SKILLS = {
    "editorial.research": "Leia o briefing e o contexto aprovado. Proponha abordagem, perguntas e fontes. Separe fatos de hipóteses. Não simule pesquisa externa como realizada.",
    "editorial.write": "Use o handoff da pesquisa e o tom da marca. Entregue texto com título e seções. Não invente resultados. Na demonstração, identifique o texto como amostra curta.",
    "editorial.review": "Leia a redação recebida. Confira aderência ao briefing e fatos. Entregue o texto revisado e pendências. Não confunda revisão estrutural com validação factual externa.",
    "visual.direction": "Defina conceito, composição, paleta e restrições conforme a marca. Entregue direção visual textual.",
    "visual.image_brief": "Transforme a direção recebida em brief com formato, composição e restrições. Este simulador não gera arquivos de imagem.",
    "video.script": "Escreva roteiro com mensagem, duração e sequência. Evite afirmações não documentadas.",
    "video.storyboard": "Use o roteiro recebido para descrever cenas, tempos, áudio e legendas. Entregue storyboard textual, sem declarar vídeo renderizado.",
    "editorial.revision": "Leia o feedback e a entrega anterior na tarefa. Faça somente os ajustes solicitados, preserve a identificação de simulação e devolva uma nova versão para aprovação.",
}
