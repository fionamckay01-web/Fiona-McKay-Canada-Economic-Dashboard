# Canada Economic Monitor

Seven official-source indicators: real GDP growth, CPI inflation, unemployment, overnight target, 10-year benchmark yield, USD/CAD and merchandise trade balance. Monthly data start January 2015; current-methodology daily FX starts in 2017. No fabricated values or historical splice.

## Deploy (no API keys)
1. Extract the ZIP. Create a public GitHub repository named `canada-economic-dashboard`, default branch `main`. Upload the contents of this folder, not the folder itself. Include `tests/test_fetch.py` and `.github/workflows/refresh_data.yml` (hidden directory; use GitHub Add file > Create new file and paste the workflow at that exact path if necessary). Include `data/.gitkeep` or let the workflow create data.
2. In Settings > Actions > General, ensure Actions is enabled and repository policy permits writing contents. In Actions, select **Refresh Canadian economic data**, then **Run workflow** on main. Open the run and its Retrieve official data step. All seven series must say OK and the run must be green. If it fails, copy the error and fix it before proceeding. Do not substitute sample numbers. A successful run commits `data/snapshot.json` and `data/refresh_log.jsonl`.
3. Go to https://share.streamlit.io, create app, choose your repo, main branch and `app.py`. Deploy using Python 3.11 if selectable. If the repository is not detected in the sidebar, enter `YOUR_USERNAME/canada-economic-dashboard` (or set the Streamlit secret/environment variable DASHBOARD_REPO if supported). The dashboard polls the public main-branch snapshot every five minutes while open. The repository workflow runs independently at 00:17, 06:17, 12:17, 18:17 UTC, subject to GitHub scheduling delays. GitHub can disable inactive public-repository schedules after 60 days; check Actions periodically.
4. Open the dashboard and take a screenshot of the overview. Trigger another workflow manually. Take a screenshot of its successful retrieval log. Click Check for scheduled update in the app and take a screenshot of the newer successful refresh timestamp. No new observation is required. The manual source refresh button retrieves directly for the current session only; it does not write to GitHub. For persistent manual refresh use Actions.
5. Open Verification & refresh log, independently visit every official source, use the displayed dates and units, enter independently calculated values and notes, download the verification CSV. Save it before another refresh. See VERIFICATION.md. Submit URL, screenshots, prompt and completed verification evidence.

## Local run
`python -m pip install -r requirements.txt`

`python -m unittest discover -s tests -v`

`python fetch_data.py`

`streamlit run app.py`

## Implementation and limitations
- StatCan WDS full-table download endpoint returns official compressed CSVs; filters select specific dimensions and assert unique vectors and expected units. Full tables can be large; first refresh can take several minutes. GDP and CPI are computed using exact 12-month lags; missing months are not interpolated. Trade uses exports minus imports in millions divided by 1,000. Source revisions are allowed. Daily series retain published observation dates only.
- The snapshot is atomic, and previous data are preserved if a retrieval or validation fails. The log records failure and the workflow is marked failed. The app warns on stale snapshots and refresh failures. Raw inputs and vector IDs are retained for auditing.
- Source table titles, rate identifiers and WDS endpoint were checked against public official documentation. Python syntax and five offline unit tests passed. Live API calls could not run in the generation environment due to DNS/network restrictions; CSV schema matches and deployed Streamlit rendering remain to be confirmed by first workflow. No successful live retrieval, verification or dashboard screenshot is claimed. If a source changes labels the strict filters fail rather than choose the wrong series.

Official API docs: https://www.statcan.gc.ca/en/developers/wds/user-guide and https://www.bankofcanada.ca/valet/docs/.
