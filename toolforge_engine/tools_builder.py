"""Ten interactive browser tools on the shared template (D-07, D-08, D-09, D-10).

Each tool page: H1, one-line lead, the tool (first input above the fold at 390px), the result,
a short explainer, then related tools. One `.btn-primary` per tool; copying uses the shared toast.
"""
from __future__ import annotations

from .catalog import SECTION_BY_SLUG, TOOL_BY_SLUG, TOOLS, tools_in
from .config import ToolForgeConfig
from .templates import Page, base_path, esc

ICON_OK = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
           'aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>')
ICON_ERR = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5" '
            'aria-hidden="true"><path d="M12 9v4M12 17h.01M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z"/></svg>')

# small shared JS helpers injected once per tool page (status line with icon + text, plan 3.3)
STATUS_JS = (
    "var OK=" + repr(ICON_OK) + ",ERR=" + repr(ICON_ERR) + ";"
    "function tfStatus(el,ok,msg){el.className='status '+(ok?'status--ok':'status--err');"
    "el.innerHTML=(ok?OK:ERR)+'<span></span>';el.lastChild.textContent=(ok?'Done: ':'Error: ')+msg;}"
)

TEXTAREA = 'spellcheck="false" autocapitalize="off" autocomplete="off"'
INPUT = 'type="text" enterkeyhint="done" autocomplete="off" spellcheck="false" autocapitalize="off"'


def _tool_html(slug: str, inner: str) -> str:
    t = TOOL_BY_SLUG[slug]
    return f'<section class="tool" data-tool="{slug}" data-section="{t["section"]}" aria-label="{esc(t["task"])}">{inner}</section>'


def _head(h1: str, lead: str) -> str:
    return f'<div class="page-head"><h1>{h1}</h1><p class="lead">{lead}</p></div>'


def _explain(title: str, paras: list[str]) -> str:
    return f'<section class="sec prose" aria-labelledby="how-t"><h2 id="how-t">{title}</h2>' + "".join(f"<p>{p}</p>" for p in paras) + "</section>"


def _more(cfg: ToolForgeConfig, slug: str) -> str:
    bp = base_path(cfg)
    t = TOOL_BY_SLUG[slug]
    sec = SECTION_BY_SLUG[t["section"]]
    links = "".join(
        f'<li><a href="{bp}/tools/{o["slug"]}.html">{esc(o["task"])}</a></li>' for o in tools_in(t["section"]) if o["slug"] != slug
    )
    links += f'<li><a href="{bp}/{sec["slug"]}/">All {esc(sec["label"])} tools</a></li>'
    return (f'<section class="sec" aria-labelledby="more-t"><h2 id="more-t">More {esc(sec["label"])} tools</h2>'
            f'<ul class="link-list">{links}</ul></section>')


def _related(cfg: ToolForgeConfig, slug: str) -> list[tuple[str, str]]:
    """Three tools from other sections (R-18 cross-category)."""
    bp = base_path(cfg)
    sec = TOOL_BY_SLUG[slug]["section"]
    others = [t for t in TOOLS if t["section"] != sec]
    start = [t["slug"] for t in TOOLS].index(slug)
    pick = [others[(start + i * 3) % len(others)] for i in range(3)]
    return [(t["task"] if t["task"].endswith(("tool", "builder", "decoder", "converter", "tester", "generator", "encoder", "explainer", "validator")) else t["task"] + " tool",
             f"{bp}/tools/{t['slug']}.html") for t in pick]


def _page(cfg: ToolForgeConfig, slug: str, desc: str, body: str) -> Page:
    t = TOOL_BY_SLUG[slug]
    sec = SECTION_BY_SLUG[t["section"]]
    bp = base_path(cfg)
    title = f"{t['task']} tool"
    return Page(
        rel=f"tools/{slug}.html",
        title=title,
        description=desc,
        body=body + _more(cfg, slug),
        kind="tool",
        section=t["section"],
        crumbs=[(sec["label"], f"{bp}/{sec['slug']}/"), (title, None)],
        schema=[{"name": t["app"]}],
        related=_related(cfg, slug),
    )


def build_all_tools(cfg: ToolForgeConfig) -> list[Page]:
    pages: list[Page] = []
    bp = base_path(cfg)

    # 1. JSON
    pages.append(_page(cfg, "json-formatter-validator",
        "Paste JSON to format it with 2 or 4 spaces, minify it, or sort keys. Syntax errors show the position. Runs in your browser.",
        _head("JSON formatter and validator", "Paste JSON to check it and format it. Nothing you paste leaves your browser.")
        + _tool_html("json-formatter-validator", f"""
<div class="tool--split tool">
  <div class="field"><label for="jIn">JSON input</label><textarea id="jIn" rows="10" {TEXTAREA}>{{"name":"ToolForge","pages":104,"active":true,"tags":["json","cron","regex"]}}</textarea></div>
  <div class="field"><label for="jOut">Formatted JSON</label><textarea id="jOut" rows="10" readonly {TEXTAREA}></textarea></div>
</div>
<div class="field"><label for="jInd">Indent</label><select id="jInd"><option value="2">2 spaces</option><option value="4">4 spaces</option><option value="tab">Tab</option></select></div>
<div class="actions">
  <button type="button" class="btn btn-primary" id="jFmt">Format</button>
  <button type="button" class="btn btn-secondary" id="jMin">Minify</button>
  <button type="button" class="btn btn-secondary" id="jSort">Sort keys</button>
  <button type="button" class="btn btn-secondary" data-copy="jOut">Copy output</button>
</div>
<p id="jStat" class="status" aria-live="polite"></p>
<script>(function(){{{STATUS_JS}
var i=document.getElementById('jIn'),o=document.getElementById('jOut'),s=document.getElementById('jStat'),ind=document.getElementById('jInd');
function pos(e,src){{var m=/position (\\d+)/.exec(e.message);if(!m)return e.message;var p=+m[1],pre=src.slice(0,p).split('\\n');return 'line '+pre.length+', column '+(pre[pre.length-1].length+1)+'. '+e.message;}}
function sortK(v){{if(Array.isArray(v))return v.map(sortK);if(v&&typeof v==='object'){{var r={{}};Object.keys(v).sort().forEach(function(k){{r[k]=sortK(v[k]);}});return r;}}return v;}}
function run(mode){{var src=i.value;if(!src.trim()){{o.value='';s.className='status';s.textContent='Paste JSON above to check it.';return;}}
try{{var v=JSON.parse(src);if(mode==='sort')v=sortK(v);var sp=ind.value==='tab'?'\\t':+ind.value;o.value=mode==='min'?JSON.stringify(v):JSON.stringify(v,null,sp);
tfStatus(s,true,'valid JSON, '+o.value.length+' characters.');}}catch(e){{o.value='';tfStatus(s,false,pos(e,src));}}}}
document.getElementById('jFmt').onclick=function(){{run('fmt');}};document.getElementById('jMin').onclick=function(){{run('min');}};
document.getElementById('jSort').onclick=function(){{run('sort');}};i.addEventListener('input',function(){{run('fmt');}});ind.onchange=function(){{run('fmt');}};run('fmt');}})();</script>""")
        + _explain("How the formatter works", [
            "The tool parses your text with the browser's built-in <code>JSON.parse</code>, the same parser your JavaScript code uses, so a message here matches the error you would see at runtime. When parsing fails, the position in the message is turned into a line and column so you can find a missing comma or an unquoted key quickly.",
            "Format re-indents with 2 spaces, 4 spaces, or tabs. Minify removes every space that is not inside a string, which is what you want for request bodies and environment variables. Sort keys orders object keys alphabetically at every depth, which makes two API responses easy to compare in a diff.",
            "JSON does not allow comments, trailing commas, or single quotes. If you need those, you are looking at JSON5 or a JavaScript object literal, and you should convert it before sending it to an API.",
        ]),
    ))

    # 2. Regex
    pages.append(_page(cfg, "regex-tester-cheatsheet",
        "Test a JavaScript regular expression against your own text and see every match with its position and capture groups.",
        _head("Regex tester", "Type a pattern and some text. Matches update as you type.")
        + _tool_html("regex-tester-cheatsheet", f"""
<div class="field-row">
  <div class="field"><label for="rPat">Pattern</label><input id="rPat" {INPUT} value="[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{{2,}}"></div>
  <div class="field"><label for="rFlg">Flags</label><input id="rFlg" {INPUT} value="g" aria-describedby="rFlgH"><span class="hint" id="rFlgH">g all matches, i ignore case, m multiline, s dot matches newline, u unicode</span></div>
</div>
<div class="field"><label for="rTxt">Test text</label><textarea id="rTxt" rows="5" {TEXTAREA}>Write to support@example.com or team@example.org for API access.</textarea></div>
<div class="result" role="region" aria-label="Matches"><p class="result__main" id="rSum"></p><pre class="out" id="rOut"></pre></div>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="rOut">Copy matches</button></div>
<script>(function(){{var p=document.getElementById('rPat'),f=document.getElementById('rFlg'),t=document.getElementById('rTxt'),o=document.getElementById('rOut'),sum=document.getElementById('rSum');
function run(){{var re,fl=f.value.replace(/[^gimsuyd]/g,'');try{{re=new RegExp(p.value,fl.indexOf('g')<0?fl+'g':fl);}}catch(e){{sum.textContent='Pattern error';o.textContent=e.message+'. Check brackets and escape special characters with a backslash.';return;}}
if(!p.value){{sum.textContent='Enter a pattern';o.textContent='';return;}}var m=Array.from(t.value.matchAll(re)).slice(0,200);
sum.textContent=m.length+(m.length===1?' match':' matches');o.textContent=m.map(function(x,n){{var g=x.length>1?'  groups: '+x.slice(1).map(function(v){{return JSON.stringify(v);}}).join(', '):'';return '#'+(n+1)+' at '+x.index+': '+JSON.stringify(x[0])+g;}}).join('\\n')||'No matches. Try the i flag or loosen the pattern.';}}
[p,f,t].forEach(function(el){{el.addEventListener('input',run);}});run();}})();</script>""")
        + _explain("Tips for testing patterns", [
            "This tester uses the JavaScript <code>RegExp</code> engine of your browser. The global flag is always on so every match is listed, with the index where it starts and the values of capture groups.",
            "Patterns behave almost the same in Python's <code>re</code> module for the common syntax: character classes, quantifiers, groups, and anchors. Lookbehind, named groups, and Unicode property escapes differ between engines, so test in the language you deploy to as well.",
            f'For ready-made patterns with a string that must match and one that must not, see the <a href="{bp}/regex/">regex pattern list</a>.',
        ]),
    ))

    # 3. Cron
    pages.append(_page(cfg, "cron-expression-builder",
        "Type a 5-field cron expression to read it in plain words and see the next 5 run times in UTC and your local time.",
        _head("Cron expression explainer", "Type a 5-field cron expression to read it in plain words and see when it runs next.")
        + _tool_html("cron-expression-builder", f"""
<div class="field"><label for="cIn">Cron expression</label><input id="cIn" {INPUT} value="0 9 * * 1-5" aria-describedby="cHint cErr"><span class="hint" id="cHint">minute, hour, day of month, month, day of week</span><span class="err" id="cErr" hidden></span></div>
<div class="chips" role="group" aria-label="Examples">
  <button type="button" class="chip" data-cron="*/15 * * * *">Every 15 min</button><button type="button" class="chip" data-cron="0 * * * *">Hourly</button>
  <button type="button" class="chip" data-cron="0 9 * * 1-5">Weekdays 09:00</button><button type="button" class="chip" data-cron="0 0 1 * *">Monthly</button>
</div>
<div class="result" role="region" aria-label="Schedule">
  <p class="result__main" id="cSay"></p>
  <div class="table-wrap" tabindex="0" role="region" aria-label="Next runs"><table><caption>Next 5 runs</caption>
    <thead><tr><th scope="col">UTC</th><th scope="col">Your time</th></tr></thead><tbody id="cNext"></tbody></table></div>
  <p class="out-label">GitHub Actions</p><pre class="out" id="cYml"></pre>
</div>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="cIn">Copy expression</button><button type="button" class="btn btn-secondary" data-copy="cYml">Copy YAML</button></div>
<script>(function(){{
var R=[[0,59],[0,23],[1,31],[1,12],[0,7]],MON=['','January','February','March','April','May','June','July','August','September','October','November','December'],
DOW=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'],MN={{jan:1,feb:2,mar:3,apr:4,may:5,jun:6,jul:7,aug:8,sep:9,oct:10,nov:11,dec:12}},DN={{sun:0,mon:1,tue:2,wed:3,thu:4,fri:5,sat:6}};
function names(s,map){{return s.toLowerCase().replace(/[a-z]{{3}}/g,function(w){{if(!(w in map))throw new Error('Unknown name '+w);return map[w];}});}}
function field(s,i){{var lo=R[i][0],hi=R[i][1],out={{}};s.split(',').forEach(function(p){{var m=/^(\\*|\\d+(?:-\\d+)?)(?:\\/(\\d+))?$/.exec(p);if(!m)throw new Error('Field '+(i+1)+' has an invalid part "'+p+'"');
var st=m[2]?+m[2]:1,a,b;if(st<1)throw new Error('Step must be 1 or more');if(m[1]==='*'){{a=lo;b=hi;}}else if(m[1].indexOf('-')>0){{a=+m[1].split('-')[0];b=+m[1].split('-')[1];}}else{{a=+m[1];b=m[2]?hi:a;}}
if(a<lo||b>hi||a>b)throw new Error('Field '+(i+1)+' must be between '+lo+' and '+hi);for(var v=a;v<=b;v+=st)out[v]=1;}});return Object.keys(out).map(Number).sort(function(x,y){{return x-y;}});}}
function parse(expr){{var f=expr.trim().split(/\\s+/);if(f.length!==5||!f[0])throw new Error('Enter a valid cron expression with 5 fields.');f[3]=names(f[3],MN);f[4]=names(f[4],DN);
var v=f.map(field);if(v[4].indexOf(7)>=0&&v[4].indexOf(0)<0)v[4].unshift(0);v[4]=v[4].filter(function(x){{return x!==7;}});return {{raw:f,v:v}};}}
function pad(n){{return (n<10?'0':'')+n;}}
function list(a){{return a.length<3?a.join(' and '):a.slice(0,-1).join(', ')+', and '+a[a.length-1];}}
function single(s){{return /^\\d+$/.test(s);}}
function say(c){{var r=c.raw,v=c.v,t,step=/^\\*\\/(\\d+)$/;
if(r[0]==='*'&&r[1]==='*')t='Every minute';else if(step.test(r[0])&&r[1]==='*')t='Every '+step.exec(r[0])[1]+' minutes';
else if(single(r[0])&&r[1]==='*')t=r[0]==='0'?'Every hour, on the hour':'Every hour at minute '+r[0];
else if(single(r[0])&&step.test(r[1]))t='Every '+step.exec(r[1])[1]+' hours'+(r[0]==='0'?'':' at minute '+r[0]);
else if(v[0].length*v[1].length<=4&&r[0]!=='*'&&r[1]!=='*'){{var ts=[];v[1].forEach(function(h){{v[0].forEach(function(m){{ts.push(pad(h)+':'+pad(m));}});}});t='At '+list(ts);}}
else t='At minute '+r[0]+' past hour '+r[1];
var d='';if(r[2]!=='*'&&r[4]!=='*')d='on day '+list(v[2])+' of the month or on '+list(v[4].map(function(x){{return DOW[x];}}));
else if(r[4]!=='*'){{var m=/^(\\d)-(\\d)$/.exec(r[4]);d=m?DOW[+m[1]]+' through '+DOW[+m[2]]:'on '+list(v[4].map(function(x){{return DOW[x];}}));}}
else if(r[2]!=='*')d='on day '+list(v[2])+' of the month';else if(/^At /.test(t))d='every day';
var mo=r[3]==='*'?'':'in '+list(v[3].map(function(x){{return MON[x];}}));return [t,d,mo].filter(Boolean).join(', ')+'.';}}
function next(c,n){{var v=c.v,r=c.raw,out=[],now=new Date(),d=new Date(Date.UTC(now.getUTCFullYear(),now.getUTCMonth(),now.getUTCDate()));
for(var k=0;k<366*5&&out.length<n;k++,d=new Date(d.getTime()+864e5)){{if(v[3].indexOf(d.getUTCMonth()+1)<0)continue;var dm=v[2].indexOf(d.getUTCDate())>=0,dw=v[4].indexOf(d.getUTCDay())>=0;
var ok=(r[2]==='*'||r[4]==='*')?(dm&&dw):(dm||dw);if(!ok)continue;for(var i=0;i<v[1].length&&out.length<n;i++)for(var j=0;j<v[0].length&&out.length<n;j++){{var at=new Date(d.getTime()+(v[1][i]*60+v[0][j])*6e4);if(at>now)out.push(at);}}}}return out;}}
var inp=document.getElementById('cIn'),err=document.getElementById('cErr'),sayEl=document.getElementById('cSay'),tb=document.getElementById('cNext'),y=document.getElementById('cYml');
function fmtL(d){{try{{return d.toLocaleString(undefined,{{weekday:'short',month:'short',day:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}});}}catch(e){{return d.toString();}}}}
function clearErr(){{err.hidden=true;inp.removeAttribute('aria-invalid');}}
function run(show){{var c;try{{c=parse(inp.value);}}catch(e){{if(show){{err.textContent=e.message;err.hidden=false;inp.setAttribute('aria-invalid','true');}}sayEl.textContent='Waiting for a valid expression';tb.innerHTML='';y.textContent='';return;}}
clearErr();sayEl.textContent=say(c);tb.innerHTML='';next(c,5).forEach(function(d,i){{var tr=document.createElement('tr');[d.toISOString().slice(0,16).replace('T',' '),fmtL(d)].forEach(function(x){{var td=document.createElement('td');td.textContent=x;tr.appendChild(td);}});tb.appendChild(tr);}});
y.textContent='on:\\n  schedule:\\n    - cron: "'+c.raw.join(' ')+'"';}}
window.tfCronSay=function(e){{return say(parse(e));}};
inp.addEventListener('input',function(){{run(false);}});inp.addEventListener('blur',function(){{run(true);}});inp.addEventListener('keydown',function(e){{if(e.key==='Enter'){{e.preventDefault();run(true);}}}});
document.querySelectorAll('[data-cron]').forEach(function(b){{b.addEventListener('click',function(){{inp.value=b.getAttribute('data-cron');run(true);inp.dispatchEvent(new Event('input',{{bubbles:true}}));inp.focus();}});}});run(true);}})();</script>""")
        + _explain("Reading cron fields", [
            "A standard cron expression has five fields separated by spaces: minute (0 to 59), hour (0 to 23), day of month (1 to 31), month (1 to 12 or JAN to DEC), and day of week (0 to 7 or SUN to SAT, where both 0 and 7 mean Sunday). A star means every value, <code>*/15</code> means every 15th value, <code>1-5</code> is a range, and commas join lists.",
            "When both day fields are restricted, cron runs on days that match either one, not both. <code>0 9 1 * 1</code> runs on the 1st of every month and on every Monday. The run times above follow that rule.",
            "GitHub Actions evaluates schedules in UTC and can start a scheduled run several minutes late when runners are busy, so avoid minute 0 for jobs where a few minutes matter. Linux crontab uses the server's time zone unless you set <code>CRON_TZ</code>.",
        ]),
    ))

    # 4. JWT
    pages.append(_page(cfg, "jwt-decoder-inspector",
        "Decode a JSON Web Token to read its header and claims and check the exp and iat times. The token stays in your browser.",
        _head("JWT decoder", "Paste a JSON Web Token to read its header and claims. The signature is not verified.")
        + _tool_html("jwt-decoder-inspector", f"""
<div class="field"><label for="jwtIn">Token</label><textarea id="jwtIn" rows="4" {TEXTAREA}>eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyXzIwMjciLCJuYW1lIjoiVG9vbEZvcmdlIiwiaWF0IjoxNzMyMjQwMDAwLCJleHAiOjE4OTUwMDAwMDB9.c2lnbmF0dXJl</textarea></div>
<div class="result" role="region" aria-label="Decoded token">
  <p class="status" id="jwtExp" aria-live="polite"></p>
  <div class="tool--split tool"><div><p class="out-label">Header</p><pre class="out" id="jwtH"></pre></div><div><p class="out-label">Payload</p><pre class="out" id="jwtP"></pre></div></div>
</div>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="jwtP">Copy payload</button></div>
<script>(function(){{{STATUS_JS}
function b64u(s){{s=s.replace(/-/g,'+').replace(/_/g,'/');while(s.length%4)s+='=';var b=atob(s),u=new Uint8Array(b.length);for(var i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return new TextDecoder().decode(u);}}
var i=document.getElementById('jwtIn'),h=document.getElementById('jwtH'),p=document.getElementById('jwtP'),x=document.getElementById('jwtExp');
function run(){{var parts=i.value.trim().split('.');if(parts.length<2){{h.textContent='';p.textContent='';tfStatus(x,false,'a JWT has three parts separated by dots.');return;}}
try{{var hd=JSON.parse(b64u(parts[0])),pl=JSON.parse(b64u(parts[1]));h.textContent=JSON.stringify(hd,null,2);p.textContent=JSON.stringify(pl,null,2);
var msg='decoded. ';if(pl.iat)msg+='Issued '+new Date(pl.iat*1000).toISOString().slice(0,16).replace('T',' ')+' UTC. ';
if(pl.exp){{var ex=pl.exp*1000;msg+=(Date.now()>ex?'Expired ':'Expires ')+new Date(ex).toISOString().slice(0,16).replace('T',' ')+' UTC.';tfStatus(x,Date.now()<=ex,msg);}}else tfStatus(x,true,msg+'No exp claim.');}}
catch(e){{h.textContent='';p.textContent='';tfStatus(x,false,'the header or payload is not Base64URL-encoded JSON.');}}}}
i.addEventListener('input',run);run();}})();</script>""")
        + _explain("What the decoder shows", [
            "A JWT is three Base64URL strings joined by dots: a header that names the signing algorithm, a payload with claims, and a signature. Decoding the first two parts needs no key, which is why you should never put secrets in a payload.",
            "The <code>exp</code> claim is the expiry time and <code>iat</code> the issue time, both in seconds since 1970 in UTC. A token rejected with HTTP 401 shortly after login often has a clock difference between servers or an <code>exp</code> that was set in milliseconds by mistake.",
            "This page does not check the signature. Verify tokens on your server with the issuer's key before trusting any claim.",
        ]),
    ))

    # 5. Base64 / URL / SHA-256
    pages.append(_page(cfg, "base64-url-hash-encoder",
        "Encode text to Base64 and URL form, decode Base64 back to text, and compute a SHA-256 hash with the Web Crypto API.",
        _head("Base64, URL, and SHA-256 encoder", "Type text to see its Base64, URL-encoded, and SHA-256 forms. Paste Base64 to decode it.")
        + _tool_html("base64-url-hash-encoder", f"""
<div class="field"><label for="eIn">Text</label><textarea id="eIn" rows="4" {TEXTAREA}>Hello, ToolForge</textarea></div>
<div class="result" role="region" aria-label="Encoded values">
  <p class="out-label">Base64</p><pre class="out" id="eB64"></pre>
  <p class="out-label">URL-encoded</p><pre class="out" id="eUrl"></pre>
  <p class="out-label">SHA-256 (hex)</p><pre class="out" id="eSha"></pre>
  <p class="out-label">Base64 decoded</p><pre class="out" id="eDec"></pre>
</div>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="eB64">Copy Base64</button><button type="button" class="btn btn-secondary" data-copy="eSha">Copy SHA-256</button></div>
<script>(function(){{var i=document.getElementById('eIn');
function b64(s){{var u=new TextEncoder().encode(s),b='';for(var k=0;k<u.length;k++)b+=String.fromCharCode(u[k]);return btoa(b);}}
function unb64(s){{try{{var t=s.trim().replace(/-/g,'+').replace(/_/g,'/');while(t.length%4)t+='=';var b=atob(t),u=new Uint8Array(b.length);for(var k=0;k<b.length;k++)u[k]=b.charCodeAt(k);return new TextDecoder('utf-8',{{fatal:true}}).decode(u);}}catch(e){{return 'Not valid Base64 text.';}}}}
async function run(){{var v=i.value;document.getElementById('eB64').textContent=b64(v);document.getElementById('eUrl').textContent=encodeURIComponent(v);document.getElementById('eDec').textContent=unb64(v);
if(window.crypto&&crypto.subtle){{var h=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(v));document.getElementById('eSha').textContent=Array.from(new Uint8Array(h)).map(function(b){{return b.toString(16).padStart(2,'0');}}).join('');}}
else document.getElementById('eSha').textContent='SHA-256 needs a secure (https) page.';}}
i.addEventListener('input',run);run();}})();</script>""")
        + _explain("When to use each encoding", [
            "Base64 turns bytes into 64 safe characters so binary data can travel in JSON, email, or a data URL. It is not encryption: anyone can decode it. Text is converted to UTF-8 bytes first, so Korean or emoji input round-trips correctly.",
            "URL encoding replaces characters that have a meaning in URLs, such as <code>&amp;</code>, <code>?</code>, and spaces, with percent escapes. Use it for single query parameter values, not for a whole URL.",
            "SHA-256 is a one-way hash. The same input always gives the same 64 hex characters, which makes it useful for checksums and cache keys. Do not use a plain SHA-256 to store passwords; use a slow password hash such as bcrypt or Argon2.",
        ]),
    ))

    # 6. UUID / password
    pages.append(_page(cfg, "uuid-password-generator",
        "Generate UUID v4 values and random passwords with crypto.getRandomValues. Choose how many and how long. Nothing is sent.",
        _head("UUID and password generator", "Generate random UUID v4 values or passwords with your browser's secure random generator.")
        + _tool_html("uuid-password-generator", f"""
<div class="field-row">
  <div class="field"><label for="gKind">Type</label><select id="gKind"><option value="uuid">UUID v4</option><option value="pw">Password</option></select></div>
  <div class="field"><label for="gCount">How many</label><select id="gCount"><option>1</option><option>5</option><option selected>10</option><option>50</option></select></div>
</div>
<div class="field"><label for="gLen">Password length</label><select id="gLen"><option>12</option><option>16</option><option selected>20</option><option>32</option></select></div>
<div class="actions"><button type="button" class="btn btn-primary" id="gGo">Generate</button><button type="button" class="btn btn-secondary" data-copy="gOut">Copy all</button></div>
<pre class="out" id="gOut" aria-live="polite"></pre>
<script>(function(){{var CS='ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789!@#$%^&*-_';
function pw(n){{var out='',lim=256-256%CS.length;while(out.length<n){{var b=crypto.getRandomValues(new Uint8Array(n*2));for(var i=0;i<b.length&&out.length<n;i++)if(b[i]<lim)out+=CS[b[i]%CS.length];}}return out;}}
function uuid(){{if(crypto.randomUUID)return crypto.randomUUID();var b=crypto.getRandomValues(new Uint8Array(16));b[6]=b[6]&15|64;b[8]=b[8]&63|128;var h=Array.from(b).map(function(x){{return x.toString(16).padStart(2,'0');}}).join('');return h.slice(0,8)+'-'+h.slice(8,12)+'-'+h.slice(12,16)+'-'+h.slice(16,20)+'-'+h.slice(20);}}
var k=document.getElementById('gKind'),c=document.getElementById('gCount'),l=document.getElementById('gLen'),o=document.getElementById('gOut');
function run(){{var n=+c.value,a=[];for(var i=0;i<n;i++)a.push(k.value==='uuid'?uuid():pw(+l.value));o.textContent=a.join('\\n');}}
document.getElementById('gGo').onclick=run;[k,c,l].forEach(function(e){{e.addEventListener('change',run);}});run();}})();</script>""")
        + _explain("How the values are made", [
            "Both generators use <code>crypto.getRandomValues</code>, the browser's cryptographically secure random source. UUIDs follow version 4 of RFC 9562: 122 random bits with fixed version and variant bits, so collisions are not a practical concern.",
            "Passwords draw from 66 characters with look-alikes such as 0, O, 1, l, and I removed. Bytes that would bias the choice are discarded, so every character is equally likely. A 20-character password from this set carries about 120 bits of entropy.",
            "Store generated passwords in a password manager. This page keeps nothing: closing the tab discards the list.",
        ]),
    ))

    # 7. Prompt builder
    pages.append(_page(cfg, "ai-prompt-optimizer",
        "Assemble a prompt from role, audience, task, and output format, then copy it. Shows an estimated token count.",
        _head("AI prompt builder", "Fill in four parts to get a structured prompt you can paste into any chat model.")
        + _tool_html("ai-prompt-optimizer", f"""
<div class="field-row">
  <div class="field"><label for="pRole">Role</label><input id="pRole" {INPUT} value="Senior backend engineer"></div>
  <div class="field"><label for="pAud">Audience</label><input id="pAud" {INPUT} value="Developers new to the codebase"></div>
</div>
<div class="field"><label for="pTask">Task</label><textarea id="pTask" rows="3" {TEXTAREA}>Explain how the retry logic in the attached function works and list the edge cases it misses.</textarea></div>
<div class="field"><label for="pFmt">Output format</label><input id="pFmt" {INPUT} value="Short sections with a bullet list of edge cases"></div>
<div class="result" role="region" aria-label="Prompt"><pre class="out" id="pOut"></pre><p id="pTok" class="hint"></p></div>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="pOut">Copy prompt</button></div>
<script>(function(){{var ids=['pRole','pAud','pTask','pFmt'],o=document.getElementById('pOut'),tk=document.getElementById('pTok');
function v(id){{return document.getElementById(id).value.trim();}}
function run(){{var t='Role: You are a '+v('pRole')+'.\\nAudience: '+v('pAud')+'.\\nTask: '+v('pTask')+'\\nConstraints: Be specific. If information is missing, ask before assuming.\\nOutput format: '+v('pFmt')+'.';
o.textContent=t;tk.textContent='About '+Math.ceil(t.length/4)+' tokens (estimate: characters divided by 4; '+t.length+' characters).';}}
ids.forEach(function(id){{document.getElementById(id).addEventListener('input',run);}});run();}})();</script>""")
        + _explain("About the token estimate", [
            "Language models count text in tokens, pieces of words defined by each model's tokenizer. For English prose one token is roughly four characters, so the count above divides the character count by four. Code, numbers, and Korean text usually take more tokens per character, so treat the number as an estimate, not a bill.",
            "Splitting a prompt into role, audience, task, constraints, and format makes it easier to change one part at a time and compare results. Keep the task to one job; if you need two outputs, run two prompts.",
            f'For starting points, see the <a href="{bp}/prompts/">prompt templates</a>.',
        ]),
    ))

    # 8. Meta / OG
    pages.append(_page(cfg, "seo-meta-og-generator",
        "Write a page title and description with live length checks and copy the meta, canonical, and Open Graph tags.",
        _head("Meta and Open Graph tag tool", "Write a title and description, check their length, and copy the tags.")
        + _tool_html("seo-meta-og-generator", f"""
<div class="field"><label for="mT">Page title</label><input id="mT" {INPUT} value="JSON formatter and validator tool | ToolForge" aria-describedby="mTc"><span class="hint" id="mTc"></span></div>
<div class="field"><label for="mD">Description</label><textarea id="mD" rows="3" {TEXTAREA} aria-describedby="mDc">Paste JSON to format it, minify it, or sort keys. Syntax errors show the line and column.</textarea><span class="hint" id="mDc"></span></div>
<div class="field"><label for="mU">Canonical URL</label><input id="mU" {INPUT} value="https://example.com/tools/json-formatter.html"></div>
<pre class="out" id="mOut"></pre>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="mOut">Copy tags</button></div>
<script>(function(){{function e(s){{return s.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;');}}
var t=document.getElementById('mT'),d=document.getElementById('mD'),u=document.getElementById('mU');
function run(){{var tl=t.value.length,dl=d.value.length;document.getElementById('mTc').textContent=tl+' of 60 characters'+(tl>60?', long titles are cut in results':'');
document.getElementById('mDc').textContent=dl+' of 155 characters'+(dl>155?', long descriptions are cut in results':'');
document.getElementById('mOut').textContent='<title>'+e(t.value)+'</title>\\n<meta name="description" content="'+e(d.value)+'">\\n<link rel="canonical" href="'+e(u.value)+'">\\n<meta property="og:title" content="'+e(t.value)+'">\\n<meta property="og:description" content="'+e(d.value)+'">\\n<meta property="og:url" content="'+e(u.value)+'">\\n<meta property="og:type" content="website">';}}
[t,d,u].forEach(function(x){{x.addEventListener('input',run);}});run();}})();</script>""")
        + _explain("Length limits in search results", [
            "Search engines cut titles by pixel width, which works out to about 60 characters for English text, and descriptions to about 155 characters on desktop. The counters above use those numbers as a guide; keep the words people search for in the first half so they survive the cut.",
            "The canonical tag tells search engines which URL to index when the same content is reachable at several addresses. Open Graph tags control the title, description, and link shown when the page is shared in chat apps and social networks.",
            "Every value is escaped for HTML, so quotes and ampersands in your text do not break the tags.",
        ]),
    ))

    # 9. UTM
    pages.append(_page(cfg, "utm-campaign-builder",
        "Add utm_source, utm_medium, and utm_campaign to a link so Google Analytics 4 attributes visits to the right campaign.",
        _head("UTM campaign link builder", "Fill in the link and campaign fields to get a tagged URL for analytics.")
        + _tool_html("utm-campaign-builder", f"""
<div class="field"><label for="uBase">Website URL</label><input id="uBase" {INPUT} value="https://example.com/pricing" aria-describedby="uErr"><span class="err" id="uErr" hidden></span></div>
<div class="field-row">
  <div class="field"><label for="uSrc">Source (utm_source)</label><input id="uSrc" {INPUT} value="newsletter"></div>
  <div class="field"><label for="uMed">Medium (utm_medium)</label><input id="uMed" {INPUT} value="email"></div>
  <div class="field"><label for="uCmp">Campaign (utm_campaign)</label><input id="uCmp" {INPUT} value="spring_launch"></div>
  <div class="field"><label for="uCnt">Content (utm_content, optional)</label><input id="uCnt" {INPUT} value=""></div>
</div>
<pre class="out" id="uOut"></pre>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="uOut">Copy URL</button></div>
<script>(function(){{var ids=['uSrc','uMed','uCmp','uCnt'],keys=['utm_source','utm_medium','utm_campaign','utm_content'],b=document.getElementById('uBase'),o=document.getElementById('uOut'),er=document.getElementById('uErr');
function run(){{try{{var u=new URL(b.value.trim());ids.forEach(function(id,i){{var v=document.getElementById(id).value.trim().toLowerCase().replace(/\\s+/g,'_');if(v)u.searchParams.set(keys[i],v);else u.searchParams.delete(keys[i]);}});o.textContent=u.toString();er.hidden=true;b.removeAttribute('aria-invalid');}}
catch(e){{o.textContent='';er.textContent='Enter a full URL that starts with https://';er.hidden=false;b.setAttribute('aria-invalid','true');}}}}
[b].concat(ids.map(function(id){{return document.getElementById(id);}})).forEach(function(x){{x.addEventListener('input',run);}});run();}})();</script>""")
        + _explain("Naming campaign parameters", [
            "Analytics groups traffic by the exact text of each parameter, so <code>Email</code> and <code>email</code> become two sources. The builder lowercases values and replaces spaces with underscores to keep reports clean.",
            "Use source for where the link sits (newsletter, partner site), medium for the channel type (email, social, cpc), and campaign for the promotion. Add content only when you compare two links in the same message.",
            "Do not add UTM parameters to links inside your own site. They start a new session in Google Analytics 4 and hide the real referrer.",
        ]),
    ))

    # 10. Markdown
    pages.append(_page(cfg, "markdown-html-converter",
        "Convert Markdown headings, lists, emphasis, code, and links to HTML and see a live preview. Raw HTML in the input is escaped.",
        _head("Markdown to HTML converter", "Write Markdown to see the HTML and a rendered preview side by side.")
        + _tool_html("markdown-html-converter", f"""
<div class="tool--split tool">
  <div class="field"><label for="mdIn">Markdown</label><textarea id="mdIn" rows="10" {TEXTAREA}># Release notes

Version **2.1** adds a `--dry-run` flag.

- Faster builds
- Clearer errors

Read the [changelog](https://example.com/changelog).</textarea></div>
  <div><p class="out-label">Preview</p><div class="md-preview" id="mdPrev" aria-live="polite"></div></div>
</div>
<p class="out-label">HTML</p><pre class="out" id="mdOut"></pre>
<div class="actions"><button type="button" class="btn btn-primary" data-copy="mdOut">Copy HTML</button></div>
<script>(function(){{function esc(s){{return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}}
function inline(s){{return esc(s).replace(/`([^`]+)`/g,'<code>$1</code>').replace(/\\*\\*([^*]+)\\*\\*/g,'<strong>$1</strong>').replace(/\\*([^*]+)\\*/g,'<em>$1</em>')
.replace(/\\[([^\\]]+)\\]\\((https?:\\/\\/[^\\s)]+)\\)/g,'<a href="$2">$1</a>');}}
function md(src){{var out=[],para=[],list=null,code=null;function flush(){{if(para.length){{out.push('<p>'+inline(para.join(' '))+'</p>');para=[];}}if(list){{out.push('<'+list.t+'>'+list.i.map(function(x){{return '<li>'+inline(x)+'</li>';}}).join('')+'</'+list.t+'>');list=null;}}}}
src.split('\\n').forEach(function(l){{if(code!==null){{if(/^```/.test(l)){{out.push('<pre><code>'+esc(code.join('\\n'))+'</code></pre>');code=null;}}else code.push(l);return;}}
if(/^```/.test(l)){{flush();code=[];return;}}var h=/^(#{{1,6}})\\s+(.*)$/.exec(l);if(h){{flush();out.push('<h'+h[1].length+'>'+inline(h[2])+'</h'+h[1].length+'>');return;}}
var u=/^\\s*[-*+]\\s+(.*)$/.exec(l),o=/^\\s*\\d+\\.\\s+(.*)$/.exec(l);if(u||o){{var t=u?'ul':'ol';if(para.length)flush();if(list&&list.t!==t)flush();list=list||{{t:t,i:[]}};list.i.push((u||o)[1]);return;}}
if(!l.trim()){{flush();return;}}if(list)flush();para.push(l.trim());}});if(code!==null)out.push('<pre><code>'+esc(code.join('\\n'))+'</code></pre>');flush();return out.join('\\n');}}
var i=document.getElementById('mdIn');function run(){{var h=md(i.value);document.getElementById('mdOut').textContent=h;document.getElementById('mdPrev').innerHTML=h;}}
i.addEventListener('input',run);run();}})();</script>""")
        + _explain("What the converter supports", [
            "The converter handles the Markdown you write most: headings with one to six <code>#</code>, paragraphs, bullet and numbered lists, bold, italic, inline code, fenced code blocks, and links that start with http or https.",
            "Any HTML you type is escaped instead of rendered, so the preview cannot run scripts and the output is safe to paste into a CMS that expects HTML. Tables, footnotes, and images are not converted; use a full CommonMark library for those.",
            "Line breaks inside a paragraph are joined with a space, the way Markdown renderers on GitHub and most static site generators treat them.",
        ]),
    ))
    return pages
