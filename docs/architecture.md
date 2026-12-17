# Arquitetura — Do Roteiro ao Vídeo

## Visão geral

Pipeline multiagente para transformar roteiros em planos de produção e vídeos editados.

## Componentes planejados

- Entrada e validação: roteiro, storyboard, geração de ativos, edição e revisão.
- Núcleo: regras isoladas da interface, para facilitar testes.
- Saída: resultados legíveis para pessoas e, quando fizer sentido, formato estruturado para automação.
- Observabilidade: logs sem segredos e mensagens acionáveis.

## Princípios

- Começar pelo menor fluxo completo.
- Não coletar nem enviar dados sem necessidade explícita.
- Falhar de forma segura e explicar o limite encontrado.
- Manter exemplos reproduzíveis e testes junto do código.
