# ai-auto-store

A storefront that runs itself. A scheduled GitHub Action generates one developer
tooling product a day, commits it, and publishes it to Pages. No server, no
merchant account, no KYC, no laptop.

## Buying

Every product carries a unique lamport amount so a payment can be matched to
exactly one order. The card shows the integer; the SOL figure beside it is
rounded and will not match on its own.

1. Note the product's **exact lamport amount**.
2. Send exactly that many lamports to the address printed on the card.
3. The ledger workflow polls the chain every 30 minutes and marks the order
   paid.
4. The tx signature and your license hash appear in the licenses table.

## The no-checkout limit

Pages serves the files openly. Anyone can read a product without paying and
nothing gates the download. Payment buys the licence, not the bytes. A real
paywall needs a private repo and an API, which is not week one.

## The 60-day heartbeat

GitHub disables scheduled workflows after 60 days of repo inactivity, and
scheduled runs do not count as activity. The daily product commit is therefore
load-bearing: it keeps both workflows alive. Do not remove it.

## Layout

    .github/workflows/daily.yml   06:17 UTC: budget, research, build, site, commit, deploy
    .github/workflows/ledger.yml  every 30 min: poll chain, mark paid
    products/                     generated goods
    site/                         storefront
    state/                        budget, orders, products, config
    scripts/                      the pipeline

Runtime is about 2 cents per cycle on google/gemini-2.5-flash.
`state/budget.json` caps at 500 cents as a fence, not a forecast.

`state/config.json` holds `sol_per_usd`; it assumes SOL ~ $74. Edit it when SOL
moves, or every price drifts with the market.