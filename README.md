# Central de Benefícios Gratuitos

Painel mobile-first para acompanhar APIs, tokens, créditos de IA, GPU, nuvem, domínios, hospedagem, licenças e promoções verificadas na fonte oficial — com foco em benefícios utilizáveis do Brasil, sem cartão e sem renovação surpresa.

## Como funciona

- **Patrulha 3x por dia:** 08:00, 14:00 e 20:00 (Horário de Brasília).
- **Verificação rígida:** só entra o que foi confirmado em fonte oficial; campos não confirmados ficam marcados como `não verificado`.
- **Segurança:** nunca faz login, cadastro, assinatura, pagamento ou resgate sem autorização explícita.
- **Alertas seletivos no Telegram:** no máximo 5 avisos por patrulha, apenas para novos destaques **S**, vencimentos em **24h** ou riscos de cobrança/renovação em **24h**.

## Como usar localmente

```bash
python scripts/validate_catalog.py --fix --summary
python scripts/send_telegram.py --dry-run
```

## Configurar alertas no Telegram

1. Copie `.env.example` para `.env`.
2. Crie um bot no `@BotFather` e preencha `TELEGRAM_BOT_TOKEN`.
3. Envie uma mensagem para o bot e preencha seu `TELEGRAM_CHAT_ID`.
4. Teste com `python scripts/send_telegram.py --test`.

## Estado no celular

As marcações de **Minha coleção**, **Já resgatados** e **lembrete de renovação** ficam salvas localmente no navegador (`localStorage`), com opção de exportar e importar backup em JSON direto pela barra superior do site.
