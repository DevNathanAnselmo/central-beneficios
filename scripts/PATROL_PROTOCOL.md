# Protocolo de Patrulha — Central de Benefícios Gratuitos

Este protocolo é seguido em toda patrulha automática (08:00, 14:00 e 20:00 — `America/Sao_Paulo`).

## 1. Coleta Rápida de Sinais Oficiais (antes da busca na web)

1. Rode `python scripts/patrol_collector.py --save --source-label antigravity`.
2. Leia `data/live_signals.json`: ele já traz em tempo real:
   - Modelos grátis atuais do **OpenRouter** e do **Kilo Gateway**;
   - Jogos grátis ativos na **Epic Games Store (Brasil)** com data/hora exata de encerramento;
   - Últimos commits de `open-free-llm-api/awesome-freellm-apis` no GitHub;
   - Checagem HTTP dos links oficiais ativos (apontando links `broken` / 404).
3. Use esses sinais primeiro para economizar tempo e evitar informação desatualizada.

## 2. Segurança contra Terceiros (regra rígida)

- **PROIBIDO** publicar relays/proxies comunitários, wrappers não afiliados, revendedores de chave, sites de "check-in diário" ou serviços anônimos que repassam APIs de terceiros (ex.: MegaSeek, Hollow API, Jarvis AI e equivalentes).
- Publique **somente promoções, créditos e planos oficiais e diretos** de empresas e plataformas legítimas.
- Quando uma comunidade (Reddit, X, V2EX, LINUX DO, GitHub) citar uma oferta, **confirme sempre na página oficial direta da própria empresa** antes de incluir no catálogo.

## 3. Faro para Promoções Reais (além do básico)

Não se limite aos mesmos provedores permanentes já catalogados. A cada patrulha, procure ativamente em **português, inglês e chinês**:

1. **Promoções temporárias oficiais** e cupons legítimos (janelas de 24h, fim de ano, lançamentos, hackathons, créditos bônus).
2. **Créditos altos de boas-vindas (US$ 100–300+)** de plataformas confiáveis de IA, voz, nuvem ou GPU (sempre deixando claro prazo de validade, cartão e risco de renovação).
3. **Descontos sazonais e testes em grandes planos de IA** — vigiar especialmente **Google AI Pro / Google AI Ultra**, **ChatGPT Plus/Business**, **Claude Pro/Max/Ultra**, **Cursor** e **Perplexity** no Brasil.
4. **Programas oficiais para estudantes ou open source** (ex.: Google AI para estudantes, GitHub Education, Claude for Open Source).
5. **Giveaways oficiais de 24h** (ex.: Epic Games Store Brasil).

Categorias suportadas:
- `apis-ia` — APIs e tokens de IA (prioridade máxima)
- `assinaturas-ia` — Assinaturas e planos gratuitos/promocionais de IA (prioridade máxima)
- `gpu-nuvem` — Créditos de GPU, servidores e nuvem
- `hospedagem-dominio` — Domínios e hospedagem
- `software-licenca` — Softwares, IDEs, licenças e jogos grátis oficiais
- `cupons-outros` — Cupons e promoções pontuais verificadas

## 4. Regras Inegociáveis de Veracidade

1. **Fonte oficial obrigatória:** nunca publique um benefício sem confirmar a página oficial (`https://`). Prefira sempre o link direto da página de preços, limites, cupons ou resgate em vez da página inicial.
2. **Zero invenção:** nunca invente cotas, valores em dólar/real, datas de validade, limites de requisição ou URLs.
3. **Transparência total:** qualquer campo que não esteja explicitamente confirmado na fonte oficial deve ser gravado como `"nao_verificado"` (ou `"não verificado"` em texto livre).
4. **Prioridade para o usuário:** Brasil (`America/Sao_Paulo`), sem cartão, sem renovação automática e foco em APIs/tokens/assinaturas de IA.
5. **Segurança e privacidade:**
   - **Proibido** fazer login, cadastro, pagamento, assinatura, resgate ou enviar dados pessoais sem autorização explícita.
   - Sempre preencher `privacy_note` quando a fonte informar que prompts do plano grátis podem ser usados para treino/revisão.

## 5. Classificação S / A / B / C (valor real líquido)

Avalie pelo que sobra **depois das condições**, nunca pelo marketing:

- **S:** valor excepcional e utilizável de verdade agora (cota generosa permanente, crédito oficial alto sem cartão ou promoção forte), sem renovação automática e idealmente acessível do Brasil.
- **A:** ótimo valor prático com pequenas limitações (rate limit moderado, cartão só para verificação sem cobrança automática, uso não comercial ou elegibilidade específica).
- **B:** útil para casos pontuais, mas com restrições relevantes (cartão com renovação automática se esquecer de cancelar, crédito único curto, KYC rigoroso ou cota baixa).
- **C:** benefício fraco, muito restrito ou marcado com vários pontos não verificados.

## 6. Ciclo de Atualização

1. Ler `data/benefits.json` e manter os itens existentes que ainda estão válidos (atualizar `last_verified_at` apenas dos que forem reconfirmados).
2. Substituir links quebrados (`404`/`410`) apontados em `data/live_signals.json` ou arquivar a promoção encerrada.
3. Adicionar novos benefícios **oficiais e legítimos** (sem duplicar `id` nem `official_url`).
4. Preencher `expires_at` em ISO-8601 com fuso `-03:00` quando houver data/hora exata confirmada; senão usar `null`.
5. Rodar `python scripts/validate_catalog.py --fix --summary`:
   - Deduplica por `id` e `official_url` normalizado.
   - Arquiva automaticamente o que expirou (`status = "arquivado"`).
   - Marca automaticamente como `"expirando"` o que vence em até 7 dias.
   - Atualiza `is_new_today` usando a data atual em `America/Sao_Paulo`.
   - Emite aviso para URLs genéricas (raiz `/`).
6. Rodar `python scripts/send_telegram.py`:
   - Envia **no máximo 5 avisos** por patrulha (com divisão automática acima de 3.900 caracteres).
   - Só avisa sobre: novo **nível S**, vencimento em **<= 24h** ou risco de cobrança/renovação em **<= 24h**.
   - Quando dispara alerta urgente de vencimento/cobrança, suprime o alerta redundante de "novo destaque S" para o mesmo item.
   - Se não houver novidade qualificada, trabalha em silêncio.
7. Se `data/` mudou: fazer `git add data/benefits.json data/alert_history.json data/live_signals.json data/patrol_log.json`, `git commit` e `git push origin main` (nunca commitar `.env`, logs ou arquivos temporários).
