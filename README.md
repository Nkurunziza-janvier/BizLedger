# BizLedger

BizLedger is a modern, offline-first business manager for small shops and
service businesses. It keeps everything on the computer it runs on: no account,
no internet connection, no cloud service, and no subscription.

Built with Python 3.12+, PySide6 (Qt), SQLite and SQLAlchemy.

---

## What it does

- **Dashboard** — today's sales, profit, expenses, money owed to you, money you
  owe suppliers, seven-day sales trend, expense breakdown, recent activity and
  low-stock alerts.
- **Sales** — fast point-of-sale screen, walk-in or customer sales, credit
  sales, line-item discounts, stock deduction, printable PDF receipts, voiding.
- **Products** — catalogue with buying/selling prices, stock levels, warning
  levels, categories, suppliers, stock adjustments, archive/restore.
- **Customers** — contact details, purchase history, outstanding balances and
  FIFO payment allocation.
- **Customer debt** — a dedicated "Money owed to me" list with quick payments.
- **Suppliers and purchases** — record stock purchases, update buying costs,
  track payables and allocate supplier payments.
- **Supplier debt** — a dedicated "Money I owe" list.
- **Expenses** — categories, payment methods, totals for today/week/month and
  category breakdown. Voiding keeps history without skewing totals.
- **Reports** — sales, expenses, profit, product performance, inventory,
  customer debt and supplier debt. Export any report to PDF or Excel.
- **Settings** — business profile, theme, English/Kinyarwanda language selection,
  receipt options, backup/restore, automatic daily backups and sample-data removal.
- **Polish** — light and dark themes, KPI cards, custom charts, empty states,
  pagination, global search (`Ctrl+K`), keyboard shortcuts, friendly errors and
  a crisp scalable BizLedger logo for the sidebar, app icon and receipts.

All totals, charts and reports are computed from the real database. Money is
handled with `Decimal`, never floating point.

---

## Requirements

- Windows 10 or 11, macOS 12+, or a modern Linux distribution
- Python 3.12 or newer (only needed to run from source or build)
- No internet connection is needed to use the app

The Python dependencies are listed in [`requirements.txt`](requirements.txt).

---

## Run from source

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

On first launch BizLedger asks for your business name, currency and owner name.
You can also try the sample business:

```bat
py main.py --demo --data-dir .\demo-data
```

### Command-line options

| Option | Purpose |
| --- | --- |
| `--data-dir PATH` | Use a custom data folder instead of the per-user folder. |
| `--demo` | Create the sample business automatically on an empty installation. |
| `--no-auto-backup` | Skip the automatic backup check for this launch. |
| `--debug` | Write verbose logs to `logs\bizledger.log`. |

Set `BIZLEDGER_DATA_DIR` to override the data folder for the current process.

---

## Where your data lives

Your data is deliberately stored **outside** the installation folder so the
app can be installed in a read-only location and still work.

- Windows: `%LOCALAPPDATA%\BizLedger`
- macOS: `~/Library/Application Support/BizLedger`
- Linux: `~/.local/share/BizLedger`

Inside that folder:

```
bizledger.db      live SQLite database
backups\          manual and automatic backups
exports\          generated PDF/Excel files
attachments\      business logo and attachments
logs\             rotating log files
```

Use a custom folder with `--data-dir` or `BIZLEDGER_DATA_DIR`.

> **Backups matter.** Copy the `backups` folder to a USB drive or another
> computer regularly. Settings → Backup & Restore can create a backup anywhere.

---

## Tests

The test suite covers sale totals and discounts, profit, stock movements, credit
sales and FIFO payments, supplier debt, expenses, reports, the dashboard, backup
and restore, and an offscreen Qt smoke test.

```bat
.venv\Scripts\python.exe -m pytest
```

Run a single file:

```bat
.venv\Scripts\python.exe -m pytest tests\test_sales.py -q
```

Tests use isolated temporary databases, so they never touch your real data.

### Change the language

Open **Settings → Appearance → Language** and choose **English** or
**Kinyarwanda**. The selection is stored in the local BizLedger database and is
applied immediately to the navigation, shell, pages and common controls. It is
also restored automatically the next time BizLedger starts.

---

## Build a Windows executable

The build script creates the environment, installs dependencies, runs the tests
and packages a `dist\BizLedger\BizLedger.exe` folder.

```bat
build_windows.bat
```

Or run PyInstaller directly:

```bat
.venv\Scripts\python.exe -m PyInstaller --clean --noconfirm BizLedger.spec
```

The packaged app still stores data in `%LOCALAPPDATA%\BizLedger`, never inside
`dist\BizLedger`. You can copy the `dist\BizLedger` folder to another computer
and keep using the same data folder, or point it elsewhere with `--data-dir`.

---

## Download desktop builds from GitHub

Every version tag runs the GitHub Actions release pipeline. It tests the
application and publishes downloadable archives for Windows, macOS and Linux
on the repository's [Releases page](https://github.com/Nkurunziza-janvier/BizLedger/releases).
Python is not required on a computer that uses a packaged release.

### Windows

Download `BizLedger-Setup-<version>.exe` directly from Releases and run it to
install BizLedger with Start Menu and Desktop shortcuts. Windows may show a
SmartScreen warning because the free release is not code-signed yet; choose
**More info** → **Run anyway** only when the installer came from the official
repository. Your business database stays in `%LOCALAPPDATA%\BizLedger`, safe
across upgrades and uninstalls.

### macOS

Download `BizLedger-macos-<version>.zip`, extract it, and open the BizLedger
application. On the first launch, macOS may require Control-click → **Open**.

### Linux

Download `BizLedger-linux-<version>.tar.gz`, extract it, and run the BizLedger
executable from the extracted folder. The application stores user data in
`~/.local/share/BizLedger`.

To publish a new version, create and push a version tag:

```bash
git tag v1.0.1
git push origin v1.0.1
```

GitHub Actions then runs the tests and attaches all three platform archives to
the new GitHub Release.

---

## Project structure

```
main.py                  application entry point and startup checks
app/
  config.py              per-user data paths
  core/                  money, formatting, errors, constants
  calculations/          pure sale and profit calculations
  database/              SQLite engine and session lifecycle
  models/                SQLAlchemy models
  schemas/               Pydantic input validation
  services/              business logic (no Qt)
  reports/               PDF receipts/reports and Excel export
  ui/
    components/          buttons, cards, tables, inputs, charts, pagination
    dialogs/             sale, purchase, payment, product, party, receipt...
    pages/               dashboard, sales, expenses, customers, products...
    widgets/             custom QPainter charts
    main_window.py       navigation shell and quick actions
    theme.py             design tokens, palettes and global stylesheet
  utils/                 logging and exception handling
tests/                   pytest suite
BizLedger.spec           PyInstaller build definition
build_windows.bat        one-click Windows build
```

The UI never touches ORM objects directly. Services return plain data objects,
which keeps database sessions short and the interface responsive.

---

## Safety notes

- Restoring a backup immediately replaces the live database. BizLedger makes a
  safety copy first and asks you to restart afterwards.
- Voiding a sale restores stock. A sale with recorded customer payments cannot
  be voided until those payments are handled.
- Voiding a purchase is refused if the purchased stock has already been sold.
- Archiving a customer or supplier with an outstanding balance is refused.
- Automatic backups run at most once every 20 hours and keep the 10 newest.

---

## License

Released under the MIT License. See [`LICENSE`](LICENSE).
