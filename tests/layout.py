"""Verifica offline con Chrome e risposte di prova, senza lanciare azioni."""
import json
import subprocess
import threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = root / ".check"
folder.mkdir(exist_ok=True)
data = json.loads((root / "config.example.json").read_text(encoding="utf8"))
data.update(host="PC-TEST", version=1, stats=dict(cpuName="AMD Ryzen 7 5700X 8-Core Processor",
            gpuName="NVIDIA GeForce RTX 4060",cpu=25,gpu=45,ram=55,watts=112,gpuTemp=60,vram=6.5,cpuTemp=42.5,
            vramTotal=8,ramUsed=16,ramTotal=32,down=10240,up=256,diskUsed=345,diskFree=106))
page = (root / "templates/index.html").read_text(encoding="utf8")
page = page.replace('<script src=', '''<script>
window.XMLHttpRequest=function(){this.open=function(){};this.send=function(){this.status=200;this.responseText=JSON.stringify(%s);this.onloadend()}};
</script><script src=''' % json.dumps(data))
page += '''<script>
var errors=[];
['42.5 °C','60 °C','N/D'].forEach(function(value,index){
 if(document.querySelectorAll('.thermal b')[index].textContent!==value)errors.push('temperature');
});
document.querySelectorAll('nav button').forEach(function(b){
 b.click();
 document.querySelectorAll('section,section small,#keys,.key,.model,.strip,body,nav').forEach(function(n){
 if(n.scrollWidth>n.clientWidth+1||n.scrollHeight>n.clientHeight+1)errors.push(n.className||n.tagName);
 });
});
document.querySelector('nav button').click();
document.title=[innerWidth,innerHeight,document.querySelectorAll('.key').length,errors.join(',')].join('/');
</script>'''
file = folder / 'layout.html'
file.write_text(page, encoding="utf8")
class Handler(SimpleHTTPRequestHandler):
    def do_HEAD(self):
        self.send_error(405)

    def do_GET(self):
        if self.path == "/" or self.path.split("?")[0] in assets:
            if self.path == "/":
                self.path = "/.check/layout.html"
            super().do_GET()
        else:
            self.send_error(404)

    def log_message(self, *args):
        pass


assets = {"/" + f.relative_to(root).as_posix() for f in (root/"static").rglob("*") if f.is_file()}
server = ThreadingHTTPServer(("127.0.0.1",0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
def run(height, expected):
    proc = subprocess.run([r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        "--headless","--disable-gpu","--no-first-run","--disable-background-networking",
        "--disable-extensions","--no-default-browser-check","--force-device-scale-factor=1",
        "--user-data-dir="+str(folder/"profile"),"--window-size=1040,"+str(height+151),
        "--dump-dom",f"http://127.0.0.1:{server.server_port}/"],capture_output=True,timeout=18)
    title = proc.stdout.partition(b"<title>")[2].partition(b"</title>")[0]
    print(title)
    assert title == expected.encode(), proc.stderr[-300:]


for height in (768, 680):
    run(height, f"1024/{height}/9/")

for name, script in {
    "admin": """
    document.getElementById('add').click();
    if(document.querySelectorAll('article').length===10){
        document.querySelectorAll('#profiles button')[1].click();
        if(document.querySelectorAll('article').length===6)document.title='admin';
    }""",
    "login": """
    document.querySelector('input').value='123456';
    document.querySelector('button').click();
    var message=document.getElementById('message');
    if(message.textContent.indexOf('errato')>=0){
        window.XMLHttpRequest=function(){
            this.open=function(method){this.status=method==='POST'?202:200};
            this.setRequestHeader=function(){};
            this.send=function(){
                this.responseText=JSON.stringify(this.status===202?{ok:true}:{active:false,code:'054321'});
                this.onloadend();
            };
        };
        document.querySelector('input').value='123456';
        document.querySelector('button').click();
        if(message.textContent.indexOf('054321')>=0 && document.querySelector('button').disabled)
            document.title='login';
    }
    """
}.items():
    page = (root / f"templates/{name}.html").read_text(encoding="utf8")
    response = json.dumps(dict(data=data, version=1, icons=["browser.svg"], available=[],
                               error="incorrect" if name == "login" else None))
    page = page.replace('<script src=', '''<script>
    window.XMLHttpRequest=function(){
        this.open=function(){};this.setRequestHeader=function(){};
        this.send=function(){this.status=%d;this.responseText=JSON.stringify(%s);this.onloadend()}
    };
    </script><script src=''' % (403 if name=="login" else 200,response))
    file.write_text(page + '<script>' + script + '</script>',encoding="utf8")
    run(768, name)
server.shutdown()


