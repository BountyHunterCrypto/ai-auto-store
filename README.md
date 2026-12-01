# AI Auto Store

This project generates Markdown product drafts and publishes a public catalog preview. GitHub Actions runs both jobs on hosted Ubuntu runners, so you can turn your PC off. The daily job runs at 06:17 UTC. The Bitcoin ledger job runs every 30 minutes and exits immediately while the order list is empty.

## Your first week

1. Open **Actions → daily** and inspect the latest run. A successful run writes a brief to `state/brief.json`, adds the full draft to `products/`, updates `state/products.json`, and deploys the preview. Click the deployment URL in the run to open it. The preview's product links serve the public drafts.
2. Before relying on a $5 monthly ceiling, create a dedicated OpenRouter key with a $5 credit limit and a monthly reset. In **Settings → Secrets and variables → Actions**, replace `OPENROUTER_API_KEY` with that key. The supplied scripts read `usage.total_cost` and default to one cent if that field is absent. They round to whole cents, check only at the start of a run, and persist charges only when the commit succeeds. Use OpenRouter's usage dashboard for the actual bill. [OpenRouter keys](https://openrouter.ai/settings/keys)
3. The ledger uses Bitcoin mainnet. In Exodus, select **Bitcoin → Receive** and copy your public BTC receive address. Set the repository Actions secret `EXODUS_ADDRESS` to that value. The workflow only needs the public address. With an empty `state/orders.json`, this can wait.
4. When you return, compare the daily runs with the catalog commits, inspect each draft for accuracy and usefulness, and compare actual revenue with actual costs. A generated draft or a listed price records no sale. To interrupt either schedule, open its **Actions** page and choose **… → Disable workflow**. Re-enable it there to resume. GitHub can delay scheduled jobs and disables public-repository schedules after 60 days without repository activity. [GitHub schedule documentation](https://docs.github.com/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule)

## Selling a download

Use GitHub Pages for this project preview. GitHub restricts using Pages to run an online business or e-commerce site. Publish the commercial storefront and checkout on a commerce host. [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits)

For a first sale, choose a reviewed draft, prepare a paid edition, and upload that edition privately to a digital-download platform such as Gumroad. Connect your payout method, set your price, enable delivery after payment, and use the platform's test-purchase feature to verify the receipt and download. Share the commercial product URL with buyers. Keep only free samples in this public repository. The current workflow commits the complete generated drafts, and the preview has no checkout or private delivery.

If you build your own Bitcoin checkout, use a private order database, unique invoice addresses, confirmed transactions, and single-use download tokens. The example scanner matches by amount, reads a single page of recent transactions, and derives a license from a public transaction ID. It does not create orders or establish payment finality. Keep customer details, license secrets, and paid files out of Git history.
