"""Extract the DSP block from index.html, run simulated borewell echoes through it
in headless Chrome, and print the detected depths."""
import pathlib, re, subprocess, sys

here = pathlib.Path(__file__).resolve().parent
src = (here.parent / "index.html").read_text(encoding="utf-8")
m = re.search(r"// BEGIN DSP(.*?)// END DSP", src, re.S)
if not m:
    sys.exit("DSP block not found")
dsp = m.group(1)

sim = r"""
let seed = 12345;
function rnd() { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; }
function gauss() { let u = 0; while (u === 0) u = rnd(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(2 * Math.PI * rnd()); }
const FT = DSP.FT, fs = 48000, c = 347.7;

function chirpTest(name, echoes, noise, lat, reps, maxFt) {
  const tpl = DSP.makeChirp(fs, 500, 4000, 0.2);
  const rtMax = 2 * maxFt * FT / 320 + 0.05, segLen = Math.ceil(rtMax * fs);
  const P = rtMax + 0.2 + 1.2, lead = 0.7;
  const rec = new Float32Array(Math.ceil((lead + reps * P + 0.3) * fs) + 4096);
  const starts = [];
  for (let k = 0; k < reps; k++) {
    const nominal = (lead + k * P) * fs;
    starts.push(nominal + 4096 - 0.2 * fs);
    const actual = Math.round(nominal + 4096 + lat * fs);
    const add = (d, a) => { for (let i = 0; i < tpl.length; i++) { const j = d + i; if (j < rec.length) rec[j] += a * tpl[i]; } };
    add(actual, 1.2); // loud direct sound (will clip)
    for (const [ft, a] of echoes) add(actual + Math.round(2 * ft * FT / c * fs), a);
  }
  for (let i = 0; i < rec.length; i++) { rec[i] += noise * gauss(); rec[i] = Math.max(-1, Math.min(1, rec[i])); }
  const res = DSP.alignAndAverage(rec, fs, starts, segLen, Math.round(1.0 * fs), tpl, 400, 4500);
  const r = DSP.findEchoes(res.env, fs, c, 50, maxFt, 0);
  const b = r.cands[0];
  return { name, count: res.count, best: b ? +b.ft.toFixed(1) : null, snr: b ? +b.snr.toFixed(2) : null,
           quality: b ? DSP.quality(b.snr, res.count) : 'none', all: r.cands.map(x => +x.ft.toFixed(0)) };
}

function bangTest(name, echoFt, echoAmp, noise, nb, maxFt) {
  const rtMax = 2 * maxFt * FT / 320 + 0.05, segLen = Math.ceil(rtMax * fs);
  const gap = Math.max(5, Math.ceil(rtMax + 1));
  const rec = new Float32Array(Math.ceil((nb * gap + 1.5) * fs));
  const burst = new Float32Array(Math.round(0.004 * fs));
  for (let i = 0; i < burst.length; i++) burst[i] = gauss() * Math.exp(-i / (0.0008 * fs));
  for (let k = 0; k < nb; k++) {
    const t = Math.round((0.8 + k * gap + 0.3 * rnd()) * fs);
    const a = 0.6 + 0.3 * rnd();
    const add = (d, amp) => { for (let i = 0; i < burst.length; i++) if (d + i < rec.length) rec[d + i] += amp * burst[i]; };
    add(t, a);
    if (echoFt) add(t + Math.round(2 * echoFt * FT / c * fs), a * echoAmp);
  }
  for (let i = 0; i < rec.length; i++) rec[i] += noise * gauss() + 0.05 * Math.sin(2 * Math.PI * 50 * i / fs);
  const bangs = DSP.detectBangs(rec, fs, Math.round((rtMax + 0.3) * fs));
  const res = DSP.alignAndAverage(rec, fs, bangs.map(b => b - 0.02 * fs), segLen, Math.round(0.06 * fs), null, 300, 6000);
  const r = DSP.findEchoes(res.env, fs, c, 50, maxFt, 0);
  const b = r.cands[0];
  return { name, bangsFound: bangs.length, best: b ? +b.ft.toFixed(1) : null, snr: b ? +b.snr.toFixed(2) : null,
           quality: b ? DSP.quality(b.snr, res.count) : 'none' };
}

const out = [];
const t0 = performance.now();
out.push(chirpTest('chirp 600ft weak echo + joint at 90ft', [[90, 0.02], [600, 0.004]], 0.02, 0.15, 10, 1200));
out.push(chirpTest('chirp 1100ft very weak echo', [[1100, 0.0015]], 0.02, 0.35, 10, 1200));
out.push(chirpTest('chirp 700ft, 3 repeats, zero latency', [[700, 0.01]], 0.02, 0.0, 3, 1200));
out.push(chirpTest('chirp NO echo (should be none/weak)', [], 0.02, 0.15, 10, 1200));
out.push(bangTest('bang 700ft echo', 700, 0.02, 0.002, 6, 1200));
out.push(bangTest('bang NO echo (should be none/weak)', 0, 0, 0.002, 6, 1200));
out.push({ ms: Math.round(performance.now() - t0) });
document.getElementById('out').textContent = JSON.stringify(out);
"""

html = f"<!DOCTYPE html><html><body><pre id='out'>RUNNING</pre><script>{dsp}\ntry{{{sim}}}catch(e){{document.getElementById('out').textContent='ERR '+e.stack}}</script></body></html>"
test_html = here / "test.html"
test_html.write_text(html, encoding="utf-8")

chrome = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
p = subprocess.run([chrome, "--headless=new", "--disable-gpu", "--virtual-time-budget=120000",
                    "--dump-dom", test_html.as_uri()], capture_output=True, text=True, timeout=300)
m2 = re.search(r"<pre id=\"out\">(.*?)</pre>", p.stdout, re.S)
print(m2.group(1) if m2 else p.stdout[-2000:] + p.stderr[-2000:])
