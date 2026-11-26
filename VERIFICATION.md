# Independent verification (complete after deployment)
Use the original provider's table, not the dashboard's raw numbers alone. Record retrieval date, reference month/business day, source URL, raw inputs, calculation, dashboard value and difference. Keep screenshots or downloaded official data. Use the same data vintage and precision.

| Indicator | Source check | Formula / units |
|---|---|---|
| GDP | https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=3610043401 ; all industries, seasonally adjusted, chained dollars, current and prior-year month | 100*(current/prior-1), % |
| CPI | https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1810000401 ; Canada, all-items, current and prior-year month | 100*(current/prior-1), % |
| Unemployment | https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1410028701 ; Canada, total gender, age 15+, seasonally adjusted estimate | direct % |
| Overnight target | https://www.bankofcanada.ca/rates/interest-rates/canadian-interest-rates/ ; V39079 | direct % |
| 10-year yield | https://www.bankofcanada.ca/rates/interest-rates/lookup-bond-yields/ ; V39055 | direct % |
| USD/CAD | https://www.bankofcanada.ca/rates/exchange/daily-exchange-rates/ ; FXUSDCAD | CAD per USD |
| Trade | https://www150.statcan.gc.ca/t1/tbl1/en/tv.action?pid=1210001101 ; all countries, balance of payments, seasonally adjusted export and import | (exports-imports)/1000, CAD billions |

Refresh evidence: first snapshot timestamp: ____; second snapshot timestamp: ____; workflow run URL: ____; outcome: ____; observation dates changed? ____ (not required). Attach screenshots. All checks pending until performed.
