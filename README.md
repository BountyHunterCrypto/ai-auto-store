# ai-auto-store

Browse developer tools, read a preview, and choose a payment method on the [storefront](https://bountyhuntercrypto.github.io/ai-auto-store/).

## Pay by card on Ko-fi

Choose **Buy — card** to open the product's Ko-fi listing. Ko-fi handles checkout and delivers the plaintext file. Card buyers never need a decryption key.

The owner supplies each product's Ko-fi shop URL in `state/buy.json`. Until a valid URL is set, the card shows a placeholder such as **set buy link ($3)**. The SOL option remains available.

## Pay with SOL

1. Copy the **exact lamport integer** and recipient address from the product card. The displayed SOL amount is rounded.
2. Send exactly that many lamports to that address. The ledger checks the chain every 30 minutes and matches the amount to an open order.
3. After the next storefront publish, find your transaction signature in the **licenses** table. Copy the decryption key beside the license.
4. Download the product's **encrypted file**. Replace `FILE.md` with its filename and `KEY` with the published key.

```sh
openssl enc -d -aes-256-cbc -pbkdf2 -a -A -in FILE.md -out product.md -pass pass:KEY
```

## The no-checkout limit

GitHub Pages has no checkout or buyer accounts. Both payment options deliver the same product. Ko-fi delivers it directly, while SOL uses the encrypted copy and public receipt. The source files in `products/` remain plaintext in this public repository, so anyone can read them without paying.

## The 60-day heartbeat

GitHub disables scheduled workflows after 60 days of repository inactivity. Scheduled runs alone do not count as activity. The daily product commit and the watchdog's heartbeat commit keep the repository active.
