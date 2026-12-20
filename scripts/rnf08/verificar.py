import base64
import json
import os
import subprocess
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright

testdir=Path(os.environ.get('RNF08_OUTPUT',Path(__file__).resolve().parent)).resolve()
testdir.mkdir(parents=True,exist_ok=True)
base=os.environ.get("RNF08_URL","http://127.0.0.1:58108")
default_vendor=testdir/"vendor"
if not default_vendor.is_dir():
    from importlib.util import find_spec
    sidecar=find_spec("drf_spectacular_sidecar")
    if sidecar and sidecar.submodule_search_locations:
        default_vendor=Path(next(iter(sidecar.submodule_search_locations)))
vendor=next(Path(os.environ.get("RNF08_VENDOR",default_vendor)).rglob("swagger-ui-bundle.js")).parent
fixtures=json.loads(Path(os.environ["RNF08_FIXTURES"]).read_text())
findings={"rnf":"RNF08","git_commit":os.environ.get("RNF08_COMMIT","unknown"),"tool":"Swagger UI de drf-spectacular, interacciones en navegador vía Playwright","swagger_assets":"Mismos archivos de Swagger UI, servidos localmente desde drf-spectacular-sidecar para no depender de un CDN","viewport_solicitado":[1440,900],"navegadores":[]}
pdfbin=os.environ.get("RNF08_PDFTOTEXT","pdftotext")

def fill_params(op,params):
    for name,val in params.items():
        field=op.locator(f'tr[data-param-name="{name}"]')
        if field.locator("select").count():
            field.locator("select").select_option(val)
        else:
            field.locator("input").fill(str(val))

def execute(page,method,pattern,url=None,payload=None,params=None,expected=200):
    url=url or pattern
    op=page.locator('.opblock').filter(has=page.locator(f'.opblock-summary-path[data-path="{pattern}"]')).filter(has=page.locator('.opblock-summary-method',has_text=method))
    op.wait_for()
    open_button=op.locator('button.opblock-summary-control')
    if open_button.get_attribute('aria-expanded') != 'true': open_button.click()
    op.locator('button.try-out__btn').first.wait_for()
    try_out=op.get_by_role('button',name='Try it out',exact=True)
    if try_out.count(): try_out.click()
    if params: fill_params(op,params)
    if payload: op.locator('textarea.body-param__text').fill(json.dumps(payload,ensure_ascii=False))
    with page.expect_response(lambda r:urlparse(r.url).path==url and r.request.method==method) as event:
        op.locator('.execute').click()
    r=event.value
    assert r.status==expected,(method,url,r.status,r.text()[:1600])
    if url != '/api/caja/comprobantes/pdf/':
        op.locator('button.opblock-summary-control').click()
    return r

def authorize(page,token):
    page.evaluate("value => ui.authActions.authorize({tokenAuth:{name:'tokenAuth',value:'Token '+value,schema:{type:'apiKey',in:'header',name:'Authorization'}}})",token)

def verify(pw,engine,config,offset,cedula):
    browser=engine.launch(**config)
    try:
        page=browser.new_page(viewport={"width":1440,"height":900})
        page.set_default_timeout(12000)
        page.add_init_script("""(() => {
          const fetchActual = window.fetch.bind(window);
          window.fetch = async (...args) => {
            const response = await fetchActual(...args);
            if (response.ok && new URL(response.url).pathname.endsWith('/comprobantes/pdf/')) {
              const duplicate = response.clone();
              duplicate.blob().then(blob => {
                const reader = new FileReader();
                reader.onload = () => { window.rnf08PDF = reader.result.split(',')[1]; };
                reader.readAsDataURL(blob);
              });
            }
            return response;
          };
        })()""")
        assets={"swagger-ui-bundle.js":"application/javascript","swagger-ui-standalone-preset.js":"application/javascript","swagger-ui.css":"text/css","favicon-32x32.png":"image/png"}
        def mirror(route):
            file=urlparse(route.request.url).path.split("/")[-1]
            if file in assets:
                route.fulfill(path=str(vendor/file),content_type=assets[file])
            else:
                route.abort()
        page.route("https://cdn.jsdelivr.net/npm/swagger-ui-dist@*/**",mirror)
        page.goto(base+"/api/docs/")
        page.locator(".opblock").first.wait_for()
        viewport=page.evaluate("() => ({width:innerWidth,height:innerHeight,browser:navigator.userAgent})")
        assert viewport["width"]>=1366 and viewport["height"]>=768,viewport
        checks={}
        def request(name,*args,**kwargs):
            response=execute(page,*args,**kwargs)
            checks[name]=response.status
            return response
        login=request("inicio_recepcion","POST","/api/auth/login/",payload={"username":"rnf08-recepcion","password":fixtures["password"]}).json()
        authorize(page,login["token"])
        patient=request("alta_paciente","POST","/api/pacientes/",expected=201,payload={"tipo_documento":"CEDULA","numero_documento":cedula,"nombres":"Paciente Ficticio RNF08 "+str(offset),"fecha_nacimiento":"1990-01-01","contacto":"099000000"}).json()
        assert patient["numero_documento"]==cedula
        rid=request("alta_receptor","POST","/api/pacientes/{paciente_id}/receptores/",url=f'/api/pacientes/{patient["id"]}/receptores/',params={"paciente_id": patient["id"]},expected=201,payload={"razon_social":"Receptor Ficticio RNF08","identificacion":cedula+"001","direccion":"Dirección Ficticia","contacto":"099000000"}).json()["id"]
        start=(datetime.fromisoformat(fixtures["start"])+timedelta(minutes=offset)).isoformat()
        appointment=request("reserva_cita","POST","/api/agenda/citas/",expected=201,payload={"medico":fixtures["doctor"],"paciente":patient["id"],"inicio":start,"motivo":"Consulta ficticia"}).json()
        appointments=request("consulta_cedula","GET","/api/v1/pacientes/{cedula}/citas",url=f'/api/v1/pacientes/{cedula}/citas',params={"cedula":cedula}).json()
        assert [c["id"] for c in appointments]==[appointment["id"]] and appointments[0]["estado"]=="PENDIENTE" and "motivo" not in appointments[0],appointments
        authorize(page,request("inicio_caja","POST","/api/auth/login/",payload={"username":"rnf08-caja","password":fixtures["password"]}).json()["token"])
        # Can exercise original amount-only contract or new quantity/unit-price contract.
        schema=page.evaluate("() => ui.specSelectors.specJson().toJS().components.schemas")
        draft_item={"concepto":"CONSULTA","valor":"10.00"}
        if any({"concepto","cantidad","precio_unitario"}.issubset(c.get("properties",{})) for c in schema.values()):
            draft_item={"concepto":"CONSULTA","cantidad":2,"precio_unitario":"5.00"}
        receipt=request("borrador_comprobante","POST","/api/caja/comprobantes/",expected=201,payload={"clave_idempotencia":f"RNF08-{offset}","paciente_id":patient["id"],"receptor_id":rid,"forma_pago":"TARJETA","detalles":[draft_item]}).json()
        request("confirmacion_comprobante","POST","/api/caja/comprobantes/{id}/confirmar/",url=f'/api/caja/comprobantes/{receipt["id"]}/confirmar/',params={"id":receipt["id"]})
        report=request("resumen_caja","GET","/api/caja/resumen/",params={"forma_pago":"TARJETA"}).json()
        assert float(report["neto"])>=10,report
        pdf=request("exportacion_pdf","GET","/api/caja/comprobantes/pdf/",params={"forma_pago":"TARJETA"})
        page.wait_for_function("() => Boolean(window.rnf08PDF)")
        pdf_bytes=base64.b64decode(page.evaluate("() => window.rnf08PDF"))
        assert pdf.headers["content-type"]=="application/pdf" and pdf_bytes.startswith(b"%PDF"),(pdf.headers,pdf_bytes[:10])
        extracted=subprocess.run([pdfbin,"-","-"],input=pdf_bytes,capture_output=True,check=True).stdout.decode()
        assert f'CMP-{receipt["id"]:06d}' in extracted,extracted
        screenshot=testdir/f"{engine.name}-swagger.png"
        page.locator(".opblock").filter(has=page.locator('.opblock-summary-path[data-path="/api/caja/comprobantes/pdf/"]')).scroll_into_view_if_needed()
        page.screenshot(path=str(screenshot))
        return {"engine":engine.name,"version":browser.version,"viewport":viewport,"http_status":checks,"pdf":{"type":"application/pdf","includes_receipt":True},"screenshot":screenshot.name}
    finally:
        browser.close()

errors=[]
with sync_playwright() as p:
    chromium=testdir/"chromium/root/usr/lib/chromium/chromium-headless-shell"
    chromium_options={"args":["--no-sandbox"]}
    chromium_override=os.environ.get("RNF08_CHROMIUM")
    if chromium_override or chromium.is_file():
        chromium_options["executable_path"]=chromium_override or str(chromium)
    for engine,config,offset,cedula in [(p.chromium,chromium_options,0,"0102030400"),(p.firefox,{},60,"3000000004")]:
        try:
            res=verify(p,engine,config,offset,cedula)
            findings["navegadores"].append(res)
            print(f'{res["engine"]}: {res["http_status"]}',flush=True)
        except Exception as exc:
            import traceback
            errors.append({"navegador":engine.name,"error":repr(exc),"traceback":traceback.format_exc()})
            print(f'{engine.name}: {exc}',flush=True)
    findings["errores"]=errors
(testdir/"rnf08.json").write_text(json.dumps(findings,ensure_ascii=False,indent=2)+"\n")
assert not errors,errors
