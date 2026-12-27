# Protocolo de Patrulha — Central de Benefícios Gratuitos

Este protocolo é seguido em toda patrulha automática (08:00, 14:00 e 20:00 — `America/Sao_Paulo`).

## 1. Escopo e Fontes

Pesquise em **português, inglês e chinês** por oportunidades ativas e reais em:

- **Fontes oficiais prioritárias:** documentação de preços/cotas, blogs oficiais, repositórios oficiais no GitHub.
- **Comunidades para descoberta (sempre confirmar na fonte oficial antes de publicar):** X, Reddit, GitHub, LINUX DO, V2EX.
- **Categorias suportadas:**
  - `apis-ia` — APIs e tokens de IA (prioridade máxima)
  - `assinaturas-ia` — Assinaturas e planos gratuitos/promocionais de IA (prioridade máxima)
  - `gpu-nuvem` — Créditos de GPU, servidores e nuvem
  - `hospedagem-dominio` — Domínios e hospedagem
  - `software-licenca` — Softwares, IDEs, licenças e jogos grátis oficiais
  - `cupons-outros` — Cupons e promoções pontuais verificadas

## 2. Regras Inegociáveis de Veracidade

1. **Fonte oficial obrigatória:** nunca publique um benefício que só apareceu em post de rede social ou fórum sem confirmar a página oficial (`https://`).
2. **Zero invenção:** nunca invente cotas, valores em dólar/real, datas de validade, limites de requisição ou URLs.
3. **Transparência total:** qualquer campo que não esteja explicitamente confirmado na fonte oficial deve ser gravado como `"nao_verificado"` (ou `"não verificado"` em texto livre).
4. **Prioridade para o usuário:** Brasil (`America/Sao_Paulo`), sem cartão de crédito, sem renovação automática surpresa e foco em APIs/tokens/assinaturas de IA.
5. **Segurança e privacidade:**
   - **Proibido** fazer login, cadastro, pagamento, assinatura, resgate ou enviar dados pessoais sem autorização explícita.
   - Sempre preencher `privacy_note` quando a fonte informar que prompts do plano grátis podem ser usados para treino/revisão ou quando for um serviço experimental de terceiros.

## 3. Classificação S / A / B / C (valor real líquido)

Avalie pelo que sobra **depois das condições**, nunca pelo marketing:

- **S:** valor excepcional e utilizável de verdade agora (cota generosa permanente ou promoção forte), preferencialmente sem cartão, sem renovação automática e acessível do Brasil.
- **A:** ótimo valor prático com pequenas limitações (rate limit moderado, uso não comercial, KYC simples ou poucos modelos).
- **B:** útil para testes específicos ou nichos, mas com restrições relevantes (crédito único pequeno, cartão obrigatório, expiração curta ou cota baixa).
- **C:** benefício fraco, muito restrito, só para usuário novo com várias barreiras ou marcado com vários pontos não verificados.

## 4. Ciclo de Atualização

1. Ler `data/benefits.json` e manter os itens existentes que ainda estão válidos (atualizar `last_verified_at` apenas dos que forem reconfirmados).
2. Adicionar novos benefícios confirmados na fonte oficial (sem duplicar `id` nem `official_url`).
3. Preencher `expires_at` em ISO-8601 com fuso `-03:00` quando houver data/hora exata confirmada; senão usar `null`.
4. Rodar `python scripts/validate_catalog.py --fix --summary`:
   - Deduplica por `id` e `official_url` normalizado.
   - Arquiva automaticamente o que expirou (`status = "arquivado"`).
   - Marca automaticamente como `"expirando"` o que vence em até 7 dias.
   - Atualiza `is_new_today` usando a data atual em `America/Sao_Paulo`.
5. Rodar `python scripts/send_telegram.py`:
   - Envia **no máximo 5 avisos** por patrulha.
   - Só avisa sobre: novo **nível S**, vencimento em **<= 24h** ou risco de cobrança/renovação em **<= 24h**.
   - Se não houver novidade qualificada, trabalha em silêncio.
   - Se `.env` não estiver configurado, apenas informa `TELEGRAM_NOT_CONFIGURED` e sai com código 0.
6. Se `data/benefits.json` ou `data/alert_history.json` mudaram: fazer `git add`, `git commit` e `git push origin main` (nunca commitar `.env`, logs ou arquivos temporários).
