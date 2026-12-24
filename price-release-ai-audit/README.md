# Price Release AI Audit

[Run the free browser demo](https://huggingface.co/spaces/chaitanyasrk/price-release-ai-audit) · [Download the offline edition for US$19](https://payhip.com/b/UKqDF)

Would you release a price list if its overall order value went up? These three fictional wholesale releases show where a single total can hide an expensive error. The interactive example uses 40 SKUs and 113 order lines. It needs no API key or store access.

## Example 1 · A misplaced decimal survives a tier check

One valve has these all-units rates. Each rate applies to every unit on a line when the threshold is reached.

| Quantity | Current | Draft |
| --- | ---: | ---: |
| 1–9 | 125.00 | 12.50 |
| 10–19 | 117.50 | 11.75 |
| 20–500 | 113.75 | 11.38 |

The draft charge still increases from 112.50 for nine units to 117.50 for ten. At eight units, however, a line changes from 1,000 to 100. Repeat that order twelve times and the difference is 10,800. The local model ranks this SKU first among peers in the example. Confirm the intended rate before treating an unusual move as an error.

## Example 2 · A larger order has a smaller bill

In **Volume discount**, move the slider from nine pumps to ten. Nine at 100 cost 900. Ten at 80 cost 800. With increments of one, the lowest unit rate that prevents a drop at ten is 90. At the next break the calculation must use this adjusted rate. Nineteen times 90 divided by twenty gives 85.50.

This is a mechanical test. Whether the original promotion was intentional is a separate decision.

## Example 3 · A model always has a first result

In **Routine increase**, the first SKU moves about 3%. An isolation score measures how easily a pattern is separated from its peers. It does not determine intent. Review high-impact movements independently, especially if an entire file might be wrong.

## How it works

The free demo shows precomputed Isolation Forest rankings for the fictional releases. The slider recalculates one order locally. Example amounts hold quantities constant and do not indicate actual sales.

The [downloadable edition](https://payhip.com/b/UKqDF) takes CSVs using these fields.

```csv
Catalog Title,SKU,Fixed Price,Quantity Increment,Minimum Order Quantity,Maximum Order Quantity,Quantity Break 1,Price Break 1,Quantity Break 2,Price Break 2
Trade,VALVE-08,125.00,1,1,500,10,117.50,20,113.75
```

Optional aggregate order quantities use a separate file.

```csv
Catalog Title,SKU,Quantity,Order Count
Trade,VALVE-08,8,12
```

The offline edition fits a seeded 64-tree model per catalog with at least 12 comparable SKUs and variation. Smaller samples still support exact rate comparisons, order replay and tier checks. Use one currency and positive fixed prices with up to two decimal places. Graduated tiers, taxes, coupons, live store edits and demand forecasting are outside scope.

### Does the price break include shipping?

The audit stops at the merchandise total. Before advertising “free shipping on 7 or more” in WooCommerce, check both ends of the offer.

Each sample unit costs $9 and weighs 400 g. Apply one $5 coupon per order. In the [free shipping calculator](https://chaitanyasrk-price-release-ai-audit.static.hf.space/demos/rate-check.html?utm_source=github&utm_medium=product_docs&utm_campaign=woo_rate_check&utm_content=pack_size_window_demo), enter each subtotal before the coupon and the total weight. Read **After coupon**. Free shipping requires at least $50 after discount and at most 3,000 g.

| Units | Subtotal | Weight | Shipping | Total before tax |
| ---: | ---: | ---: | ---: | ---: |
| 6 | $54 | 2,400 g | $8 | $57 |
| 7 | $63 | 2,800 g | Free | $58 |
| 8 | $72 | 3,200 g | $10 | $77 |

**The seventh unit adds $1 delivered. The eighth adds $19.** Only the seven-pack qualifies. Six falls short on spend and eight exceeds the weight cap.

The free calculator covers these fixed rules. To compare two policies across pack sizes, [Rate Check Merchant Edition](https://payhip.com/b/0mor2?utm_source=github&utm_medium=product_docs&utm_campaign=woo_rate_check&utm_content=pack_size_window) exports both shipping fees for up to 1,000 CSV rows per batch. It’s a separate $19 one-time offline desktop tool for one business’s own stores. Model one package and one zone at a time with fixed coupons. No client use, resale or live rates.
