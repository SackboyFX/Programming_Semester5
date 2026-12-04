import base64
from nicegui import ui, app, run
import ifcopenshell
import ifcopenshell.util.element
from checker import Checker, rulecheck, savecheck, summarize, writeback, collect_by_element, element_status, viewer_results
from fastapi import Response
import pandas as pd
import io
import datetime
import json
import time
import mimetypes
from pathlib import Path
from themes import THEMES, theme_css


model = None            # the uploaded IFC model
ifc_name = None         # its file name, for the download name of the checked IFC
ruleset = None          # the uploaded rules Excel (sheet "Rules")
checker = None          # the Checker of the last check
results = None          # the results of the last check {sheet name: DataFrame}
report_bytes = None     # the finished Excel report, built in the background after the check
ifc_bytes = None        # the finished checked IFC, built in the background after the check
sitelocation = "All"     # "All" = whole model, or the name of one IfcSite (picked in the app after the upload)

# Look of the app: "noir" (pink only on clickable things) or "pastel-noir" (first version) – see themes.py
THEME = "noir"
T = THEMES[THEME]

######################################################### All Functions come here ###############################################################

#IFC Upload: Accept Upload Function
async def load_ifc(document):
    global model, ifc_name
    data = await document.file.read()                       # the file's bytes
    model = ifcopenshell.file.from_string(data.decode())    # IFC is text: decode the bytes and open the model directly from memory
    ifc_name = document.file.name
    sites = [s.Name for s in model.by_type("IfcSite")]
    ifc_status.set_text(f"{ifc_name} · {len(model.by_type('IfcElement'))} elements")

    #Site picker: "All" plus every site of this model
    site_select.set_options(["All"] + sites, value="All")
    site_select.set_visibility(True)
    print("A file arrived:", ifc_name)

#Site picker: remember which site to check
def pick_site(event):
    global sitelocation
    sitelocation = event.value or "All"

#IFC Upload: Reject Upload Function
async def reject_ifc(document):
    ui.notify('File rejected - Only .IFC files allowed', type="negative")

#Excel Upload: Accept Upload Function
async def load_excel_ruleset(excel):
    global ruleset
    data = await excel.file.read()                                  # the file's bytes
    ruleset = pd.read_excel(io.BytesIO(data), sheet_name="Rules")   # xlsx is binary: no decode, BytesIO makes the bytes look like a file
    rules_status.set_text(f"{excel.file.name} · {len(ruleset)} rules")
    print("A file arrived:", excel.file.name)

#Excel Upload: Reject Upload Function
async def reject_excel_ruleset(excel):
    ui.notify('File rejected - Only .xlsx files allowed', type="negative")


#Check button: run all rules, show the results, then build both files in the background
async def runcheck():
    global checker, results, report_bytes, ifc_bytes

    if model is None or ruleset is None:
        ui.notify("Upload an IFC and a ruleset first", type="warning")
        return

    check_button.props("loading")              # spinner on the button while checking
    report_bytes = None                        # old files belong to the old check
    ifc_bytes = None
    app.state.viewer = {"ifc": None, "json": None}
    viewer_area.clear()                        # the old 3D view belongs to the old check

    # run.io_bound runs the work in a background thread, so the window doesn't freeze meanwhile
    checker = Checker(model, sitelocation)
    results = await run.io_bound(rulecheck, checker, ruleset)
    check_button.props(remove="loading")

    if not results:
        ui.notify("No rule could be checked - look at the terminal for errors", type="negative")
        return

    show_results()
    await build_files()


#Fill the results section: key figures, summary per rule, download buttons, details
def show_results():
    global report_button, ifc_button
    statuses = [element_status(r) for r in collect_by_element(results).values()]
    failed = sum(1 for s in statuses if s != "PASS")

    results_area.clear()
    with results_area:
        section_title("03", "Results")
        ui.label("Whole model" if sitelocation == "All" else f"Site: {sitelocation}").classes("pc-muted text-sm")

        # key figures
        with ui.row().classes("w-full gap-4 no-wrap"):
            kpi("Elements checked", len(statuses), T["ink"])
            kpi("Rules", len(results), T.get("rules_colour", T["accent2"]))
            kpi("Passed", len(statuses) - failed, T["pass"])
            kpi("Failed", failed, T["fail"])

        # summary: one row per rule
        with ui.card().classes("pc-card w-full p-0"):
            make_table(summarize(results)).classes("w-full").props("flat")

        # downloads: start disabled with a spinner, enabled by build_files() when the files are ready
        section_title("04", "Downloads")
        with ui.row().classes("gap-3"):
            report_button = ui.button("Report (Excel)", icon="table_view", on_click=download_report).props("unelevated loading").classes("pc-btn px-5")
            ifc_button = ui.button("Checked IFC", icon="view_in_ar", on_click=download_ifc).props("unelevated loading").classes("pc-btn px-5")
            report_button.disable()
            ifc_button.disable()
        ui.label("In the IFC: red = rule failed, green = all passed. In BIMvision: Groups → “PsetCheck FAIL” → Hide unselected.").classes("pc-muted text-sm")

        # details: the full table of one rule
        section_title("05", "Details per rule")
        ui.select(list(results), label="Choose a rule", on_change=lambda e: generatetable(results[e.value])).classes("w-96").props("outlined dense")

    table_area.clear()


#Build the Excel report and the checked IFC in the background, right after the check
async def build_files():
    global report_bytes, ifc_bytes

    def make_report():
        buffer = io.BytesIO()                 # an empty "file" that lives in memory
        savecheck(results, buffer)            # ExcelWriter writes into it instead of onto disk
        return buffer.getvalue()

    def make_ifc():
        writeback(checker, results)                    # PsetCheck + colours + groups into the model
        viewer = json.dumps(viewer_results(checker, results), default=str)   # small JSON for the 3D view (default=str: numbers from pandas)
        return checker.model.to_string().encode(), viewer   # model → text → bytes (the upload, in reverse)

    check_button.disable()                    # no new check while the model is being written

    report_bytes = await run.io_bound(make_report)
    report_button.props(remove="loading")
    report_button.enable()

    ifc_bytes, viewer_json = await run.io_bound(make_ifc)
    app.state.viewer = {"ifc": ifc_bytes, "json": viewer_json}    # what the two viewer routes hand out
    ifc_button.props(remove="loading")
    ifc_button.enable()
    show_viewer()

    check_button.enable()
    ui.notify("Report and checked IFC are ready", type="positive")


#Download buttons: the files are already built, so they just hand them over
def download_report():
    ui.download.content(report_bytes, f"Rule Check {datetime.date.today()}.xlsx")

def download_ifc():
    ui.download.content(ifc_bytes, ifc_name.removesuffix(".ifc") + "_checked.ifc")


#3D view: the viewer (folder viewer/, JavaScript) runs in the browser and loads the checked IFC from the two routes below.
#It is much faster than drawing in Python: web-ifc reads the IFC as WebAssembly, three.js draws it on the graphics card.
def show_viewer():
    viewer_area.clear()
    with viewer_area:
        section_title("06", "3D view")
        ui.label("Red = rule failed, green = all passed. Click an element to see its rules.").classes("pc-muted text-sm")
        stamp = int(time.time())     # new address after every check, so the browser doesn't show the old model from its cache
        ui.element("iframe").props(f'src="/viewer/index.html?v={stamp}"').classes("pc-card w-full").style(
            f"height:640px; border:1px solid {T['border']}; border-radius:{T['radius']}; padding:0; overflow:hidden")


#The viewer asks for two files: the checked IFC and the results JSON.
#NiceGUI runs this whole script again for every browser window, each time with fresh variables.
#So the files are kept in app.state (one place shared by all runs) and the routes are only registered by the first run.
def setup_viewer_routes():
    app.state.viewer = {"ifc": None, "json": None}

    #The viewer's own files (HTML, JavaScript, WebAssembly). Windows sometimes knows .js as text/plain, which browsers refuse for modules
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("application/wasm", ".wasm")
    app.add_static_files("/viewer", Path(__file__).parent / "viewer")

    #no-store: always the newest check, never a cached copy
    @app.get("/viewer-data/model.ifc")
    def viewer_model():
        data = app.state.viewer["ifc"]
        if data is None:
            return Response(status_code=404)
        #"identity" = not compressed: NiceGUI would otherwise gzip the big IFC on every request (seconds, and useless on your own PC)
        return Response(data, media_type="application/octet-stream", headers={"Cache-Control": "no-store", "Content-Encoding": "identity"})

    @app.get("/viewer-data/results.json")
    def viewer_data():
        data = app.state.viewer["json"]
        if data is None:
            return Response(status_code=404)
        return Response(data, media_type="application/json", headers={"Cache-Control": "no-store"})


#Show the full result table of one rule in table_area
def generatetable(dftable):
    table_area.clear()          # remove the old table
    with table_area:            # "everything created in here goes into the box"
        with ui.card().classes("pc-card w-full p-0"):
            make_table(dftable).classes("w-full max-h-[480px]").props("flat virtual-scroll")


#Small building blocks for the layout
def make_table(df):
    """ui.table from a DataFrame, with all columns left-aligned (the default right-aligns the text columns)."""
    table = ui.table.from_pandas(df)
    table.columns = [{**column, "align": "left"} for column in table.columns]
    return table

def section_title(number, text):
    with ui.row().classes("items-baseline gap-3 mt-8"):
        ui.label(number).classes("pc-label text-sm")
        ui.label(text).classes("pc-display text-3xl")

def kpi(label, value, colour):
    with ui.card().classes("pc-card flex-1 p-4"):
        bar = T["kpi_bar"] or colour       # coloured strip on top (a gradient in the holo theme)
        ui.element("div").classes("pc-kpi-bar").style(f"background:{bar}")
        ui.label(str(value)).classes("pc-display text-5xl").style(f"color:{colour}")
        ui.label(label).classes("pc-label text-xs").style(f"color:{T['muted']}")

def step_card(number, title, hint):
    card = ui.card().classes("pc-card flex-1 p-5")
    with card:
        with ui.row().classes("items-center gap-3"):
            ui.label(number).classes("pc-label text-xs px-2 py-1").style(
                f"background:{T.get('badge_bg', T['accent'])}; color:{T.get('badge_fg', T['on_accent'])}; border-radius:{T['radius']}")
            ui.label(title).classes("pc-display text-2xl")
        ui.label(hint).classes("pc-muted text-sm")
    return card



######################################################### All UI, NICEGUI comes here ###############################################################

ui.colors(primary=T["accent"], positive=T["pass"], negative=T["fail"])
ui.dark_mode(T["dark"])
ui.add_head_html(theme_css(T))

#Header bar
with ui.header().classes("pc-header items-center py-3"):
    #inner row has the same width and padding as the main column below, so the header lines up with the cards
    with ui.row().classes("w-full max-w-5xl mx-auto px-6 items-center no-wrap"):
        ui.label("PSETCHECK" if T["upper"] else "PsetCheck").classes("pc-display text-3xl").style(f"color:{T['header_fg']}")
        ui.label("IFC property check").classes("pc-label text-xs").style(f"color:{T['header_muted']}")
        ui.space()
        ui.label("Mike Khayat").classes("pc-label text-xs").style(f"color:{T['header_muted']}")
        #own logo, white (embedded as data, so no extra file route is needed)
        _logo = base64.b64encode((Path(__file__).parent / "assets" / "logo_white.png").read_bytes()).decode()
        ui.html(f'<img src="data:image/png;base64,{_logo}" alt="Mike" style="height:34px;width:auto;display:block">')

with ui.column().classes("w-full max-w-5xl mx-auto px-6 py-6 gap-2"):

    #Step 1: the two uploads side by side
    section_title("01", "Upload files")
    with ui.row().classes("w-full gap-4 no-wrap"):
        with step_card("IFC", "Model", "The IFC to check"):
            ui.upload(on_upload=load_ifc, on_rejected=reject_ifc, auto_upload=True
                      ).props("accept=.ifc flat bordered").classes("w-full")
            ifc_status = ui.label("No model yet").classes("pc-muted text-sm")
            site_select = ui.select(["All"], value="All", label="Site to check", on_change=pick_site
                                    ).classes("w-full").props("outlined dense")
            site_select.set_visibility(False)     # appears after the IFC upload
        with step_card("XLSX", "Rules", "Rules Excel with a sheet “Rules”"):
            ui.upload(on_upload=load_excel_ruleset, on_rejected=reject_excel_ruleset, auto_upload=True
                      ).props("accept=.xlsx flat bordered").classes("w-full")
            rules_status = ui.label("No rules yet").classes("pc-muted text-sm")

    #Step 2: the check
    section_title("02", "Check")
    check_button = ui.button("Run check", icon="play_arrow", on_click=runcheck).props("unelevated size=lg").classes("pc-btn w-full py-3 text-base")

    #Empty boxes, filled after a check
    results_area = ui.column().classes("w-full gap-3")    # key figures, summary, downloads, rule picker
    table_area = ui.column().classes("w-full")            # full table of the picked rule
    viewer_area = ui.column().classes("w-full gap-3")     # 3D view, filled when the checked IFC is ready

report_button = None    # created in show_results()
ifc_button = None



####################################################  Setup #########################################################################################

if not hasattr(app.state, "viewer"):    # only the first run (see setup_viewer_routes)
    setup_viewer_routes()
app.native.settings['ALLOW_DOWNLOADS'] = True
ui.run(native=True, title="PsetCheck")
