"""How-To / User Guide — generated as a standalone, searchable HTML document.

The guide is written to a temp file and opened in the user's default browser, so
it gets real hyperlinks, a live search box, and native <kbd>Ctrl+F</kbd> find.
Every module in Wood Term is documented, plus two worked walkthroughs (replaying
a simulated string into another tab, and a manual loopback).
"""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import List, Optional, Tuple

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QMessageBox, QWidget

from .. import __app_name__, __version__
from . import theme

# Stable filename so repeated opens reuse one tab-friendly file.
_HOWTO_PATH = Path(tempfile.gettempdir()) / "woodterm_howto.html"

# Table of contents: (anchor id, title). Drives both the TOC and the sections.
_TOC: List[Tuple[str, str]] = [
    ("quick", "1 · Quick start (60 seconds)"),
    ("sessions", "2 · Sessions & tabs"),
    ("connect", "3 · Connection panel (Serial · TCP · UDP)"),
    ("view", "4 · Data view (ASCII / HEX / Mixed, NMEA)"),
    ("send", "5 · Send bar (manual + repeat send)"),
    ("sim", "6 · Simulator — file playback"),
    ("log", "7 · Logging"),
    ("fwd", "8 · Forward RX → UDP repeater"),
    ("status", "9 · Status bar & statistics"),
    ("saveload", "10 · Save / load configs & workspaces"),
    ("walk1", "11 · Walkthrough: simulate a string, receive on another tab"),
    ("walk2", "12 · Walkthrough: quick manual loopback"),
]


def _sections() -> str:
    """Return the body HTML for every documented section."""
    c = theme
    return f"""
<section id="quick" class="doc">
  <h2>1 · Quick start (60 seconds)</h2>
  <ol>
    <li>A session tab opens automatically. Pick a <b>Transport</b> at the top
        (Serial, TCP Client, TCP Server, or UDP).</li>
    <li>Fill in the fields for that transport and click
        <b class="accent">Connect</b>. The config panel collapses and the status
        dot turns <span class="ok">green</span>.</li>
    <li>Incoming data appears in the main view, timestamped. Type in the
        <b>Send bar</b> at the bottom and press <kbd>Enter</kbd> to transmit.</li>
    <li>Press <kbd>Ctrl+N</kbd> (or the <b>+</b> button) for another independent
        session. Each tab has its own connection, log, and stats.</li>
  </ol>
  <p class="tip">No hardware? Jump to <a href="#walk1">section 11</a> — you can
     simulate a device and receive its output entirely inside Wood Term using two
     UDP tabs.</p>
</section>

<section id="sessions" class="doc">
  <h2>2 · Sessions &amp; tabs</h2>
  <p>Every tab is a fully independent terminal session with its own transport,
     data view, logging, forwarding, and simulator.</p>
  <table>
    <tr><th>Action</th><th>How</th></tr>
    <tr><td>New session</td><td><kbd>Ctrl+N</kbd>, the <b>+</b> corner button, or
        <i>File → New Session</i></td></tr>
    <tr><td>Close session</td><td><kbd>Ctrl+W</kbd> or the tab's <b>×</b>
        (one session is always kept open)</td></tr>
    <tr><td>Reorder tabs</td><td>Drag a tab left/right</td></tr>
    <tr><td>Rename</td><td>Automatic — the tab title becomes the connection
        summary once connected</td></tr>
    <tr><td>Font size</td><td><i>View → Font Size</i> or <kbd>Ctrl++</kbd> /
        <kbd>Ctrl+-</kbd> (applies to all data views)</td></tr>
  </table>
</section>

<section id="connect" class="doc">
  <h2>3 · Connection panel</h2>
  <p>Choose the transport from the <b>Transport</b> dropdown; the fields below
     change to match. Click <b>Connect</b> to open it and <b>Disconnect</b> to
     close. Fields are locked while connected.</p>

  <h3>Serial</h3>
  <table>
    <tr><th>Field</th><th>Meaning</th></tr>
    <tr><td>Port</td><td>Auto-detected COM/tty devices. Click <b>Refresh</b>
        after plugging in a USB adapter.</td></tr>
    <tr><td>Baud</td><td>Pick a standard rate or type any custom value.</td></tr>
    <tr><td>Data bits / Parity / Stop bits / Flow control</td>
        <td>Standard serial framing. Defaults 8-N-1, no flow control.</td></tr>
  </table>

  <h3>TCP Client</h3>
  <p>Connect <i>out</i> to a device/server. Set <b>Host</b> and <b>Port</b>.
     Enable <b>Auto-reconnect</b> to retry with backoff if the peer drops.</p>

  <h3>TCP Server</h3>
  <p>Wood Term <i>listens</i> for an incoming connection. Set the <b>Bind
     address</b> (<code>0.0.0.0</code> = all interfaces) and <b>Port</b>. The
     status shows <i>listening</i> until a client connects.</p>

  <h3>UDP</h3>
  <table>
    <tr><th>Field</th><th>Meaning</th></tr>
    <tr><td>Bind address / Bind port</td><td>Local socket to <b>receive</b> on.
        <code>0.0.0.0</code> listens on every interface.</td></tr>
    <tr><td>Remote host / Remote port</td><td>Where the Send bar transmits to
        (optional — leave blank for receive-only).</td></tr>
    <tr><td>Multicast group</td><td>Join a group such as <code>239.1.1.1</code>
        to receive multicast.</td></tr>
    <tr><td>Interface</td><td>Source interface IP on multi-NIC machines.</td></tr>
    <tr><td>Enable broadcast</td><td>Allow sending to a broadcast address
        (e.g. <code>192.168.1.255</code>).</td></tr>
  </table>
  <p class="tip">UDP is the easiest transport for the self-test in section 11
     because both the sender and receiver live on your own machine.</p>
</section>

<section id="view" class="doc">
  <h2>4 · Data view</h2>
  <p>The large panel shows received data, one timestamped entry per line.</p>
  <table>
    <tr><th>Control</th><th>What it does</th></tr>
    <tr><td><b>ASCII / HEX / Mixed</b></td><td>Display mode. <b>ASCII</b> shows
        text (control bytes as <code>&lt;CR&gt;</code> etc.); <b>HEX</b> shows hex
        bytes; <b>Mixed</b> is a hex-dump with offset + ASCII gutter.</td></tr>
    <tr><td><b>Line / Raw</b></td><td><b>Line</b> breaks output on the chosen
        delimiter (one sentence per row). <b>Raw</b> renders chunks exactly as
        received.</td></tr>
    <tr><td><b>Delim</b></td><td>Line delimiter (CR / LF / CRLF) used in Line
        mode.</td></tr>
    <tr><td><b>Auto-scroll</b></td><td>Keep the newest line in view. Uncheck to
        hold your scroll position while data streams in.</td></tr>
    <tr><td><b>Pause</b></td><td>Freeze the display; incoming data is buffered and
        flushed when you Resume.</td></tr>
    <tr><td><b>Clear</b></td><td>Empty the view.</td></tr>
  </table>
  <p><b>NMEA flagging:</b> lines starting with <code>$</code> or <code>!</code>
     are checked. A green <span class="ok">&#10003;</span> means the checksum is
     valid; a red <span class="fail">&#10007;</span> means it failed. A leading
     <code>[src:port]</code> tag is tolerated.</p>
  <p><b>Right-click</b> the view for <i>Copy</i>, <i>Copy as Hex</i>,
     <i>Select All</i>, and <i>Clear</i>.</p>
</section>

<section id="send" class="doc">
  <h2>5 · Send bar</h2>
  <p>The input row at the bottom transmits over the active connection.</p>
  <table>
    <tr><th>Control</th><th>What it does</th></tr>
    <tr><td>Text field</td><td>Type your data. <kbd>Enter</kbd> or <b>Send</b>
        transmits.</td></tr>
    <tr><td><b>Mode</b></td><td><b>ASCII</b> sends the text as typed. <b>HEX</b>
        parses the field as hex bytes (e.g. <code>24 47 50 0D 0A</code>).</td></tr>
    <tr><td><b>End</b></td><td>Line ending appended to every send (None / CR / LF
        / CRLF).</td></tr>
    <tr><td><b>Repeat</b></td><td>Resend on an interval (set the ms box). Click
        again to stop.</td></tr>
    <tr><td>History</td><td><kbd>&uarr;</kbd> / <kbd>&darr;</kbd> recall
        previously sent strings.</td></tr>
  </table>
  <p class="tip">Send is disabled until the session is connected.</p>
</section>

<section id="sim" class="doc">
  <h2>6 · Simulator — file playback</h2>
  <p>The Simulator makes Wood Term <b>act as a device</b>: it replays a text file
     of sentences out through the current connection, so you can bench-test
     without real hardware. Expand it with the <b>▸ Simulator (file
     playback)</b> toggle above the Send bar.</p>
  <table>
    <tr><th>Control</th><th>What it does</th></tr>
    <tr><td><b>Protocol</b></td><td>Pick a file from your library folder
        (<code>~/woodterm_protocols</code>). <b>Refresh</b> rescans it.</td></tr>
    <tr><td><b>Load…</b></td><td>Open any <code>.txt</code>/<code>.log</code>/
        <code>.nmea</code> file from disk.</td></tr>
    <tr><td><b>Save to library…</b></td><td>Copy the loaded file into the library
        for next time.</td></tr>
    <tr><td><b>Strip [timestamp]</b></td><td>Remove a leading
        <code>[hh:mm:ss] </code> tag so a captured <code>.log</code> replays
        cleanly.</td></tr>
    <tr><td><b>End</b></td><td>Line ending added to each replayed line (As-is /
        CR / LF / CRLF).</td></tr>
    <tr><td><b>Interval</b></td><td>Delay between lines, in ms.</td></tr>
    <tr><td><b>Loop</b></td><td>Restart at the top when the file ends.</td></tr>
    <tr><td><b>Play / Stop</b></td><td>Start or stop playback. Requires a
        connected session and a loaded file.</td></tr>
  </table>
  <p class="tip">Output goes through whatever transport the tab is connected to —
     serial, TCP, or UDP (unicast / broadcast / multicast). That is exactly what
     makes the two-tab self-test in section 11 work.</p>
</section>

<section id="log" class="doc">
  <h2>7 · Logging</h2>
  <p>The <b>Logging</b> row records the received stream to disk.</p>
  <table>
    <tr><th>Control</th><th>What it does</th></tr>
    <tr><td><b>Start / Stop Logging</b></td><td>Toggle recording.</td></tr>
    <tr><td><b>Raw (.raw)</b></td><td>Exact bytes as received — byte-perfect
        replay source.</td></tr>
    <tr><td><b>Timestamped (.log)</b></td><td>Human-readable, each line prefixed
        with a wall-clock time.</td></tr>
    <tr><td><b>Dir</b> / <b>Browse…</b></td><td>Folder for the auto-named
        files.</td></tr>
    <tr><td><b>Save As…</b></td><td>Pick the exact folder + filename; the stem is
        shared by the <code>.log</code> and <code>.raw</code> files.</td></tr>
    <tr><td><b>Rotate at</b></td><td>Start a new file once the current one passes
        this size (0 = never).</td></tr>
  </table>
</section>

<section id="fwd" class="doc">
  <h2>8 · Forward RX &rarr; UDP repeater</h2>
  <p>Re-broadcast everything this session receives out over UDP — e.g. take a
     serial feed and repeat it to the rig LAN.</p>
  <table>
    <tr><th>Control</th><th>What it does</th></tr>
    <tr><td><b>Start Forwarding</b></td><td>Begin repeating received data.</td></tr>
    <tr><td><b>Dest host / Port</b></td><td>Target: a unicast IP, a broadcast
        address, or a multicast group (224–239.x.x.x).</td></tr>
    <tr><td><b>Broadcast</b></td><td>Enable when the destination is a broadcast
        address.</td></tr>
    <tr><td><b>Per line</b> + delimiter</td><td>Send one datagram per delimited
        line (recommended for NMEA). Unchecked = forward raw chunks.</td></tr>
  </table>
</section>

<section id="status" class="doc">
  <h2>9 · Status bar &amp; statistics</h2>
  <table>
    <tr><th>Indicator</th><th>Meaning</th></tr>
    <tr><td><span class="ok">●</span> + text</td><td>Connection state / current
        action (connected, listening, logging, error…).</td></tr>
    <tr><td><b>RX</b> / <b>TX</b></td><td>Total bytes received /
        transmitted.</td></tr>
    <tr><td><b class="hex">FWD</b></td><td>Bytes repeated by the UDP
        forwarder.</td></tr>
    <tr><td><b class="ts">Hz</b></td><td>Messages received in the last
        second.</td></tr>
    <tr><td><b>00:00:00</b></td><td>Time since connect.</td></tr>
  </table>
</section>

<section id="saveload" class="doc">
  <h2>10 · Save / load configs &amp; workspaces</h2>
  <table>
    <tr><th>Menu item</th><th>What it saves</th></tr>
    <tr><td><i>File → Save Session Config…</i> (<kbd>Ctrl+S</kbd>)</td>
        <td>The current tab: transport, logging, forwarding, simulator, and view
        options.</td></tr>
    <tr><td><i>File → Open Session Config…</i> (<kbd>Ctrl+O</kbd>)</td>
        <td>Restore a saved session into a new tab.</td></tr>
    <tr><td><i>File → Save Workspace (All Tabs)…</i></td><td>Every open session in
        one file.</td></tr>
    <tr><td><i>File → Open Workspace…</i></td><td>Reopen all saved
        sessions.</td></tr>
  </table>
  <p class="tip">Files are plain JSON in <code>~/woodterm_configs</code> — easy to
     share with a colleague or commit alongside a survey job.</p>
</section>

<section id="walk1" class="doc">
  <h2>11 · Walkthrough: send a simulated string and receive it on another tab</h2>
  <p>This is the full self-test — no hardware needed. <b>Tab A</b> pretends to be
     the device and plays a protocol file; <b>Tab B</b> receives it. Both talk
     over UDP loopback on <code>127.0.0.1</code>.</p>

  <h3 class="hex">Set up Tab B — the receiver (do this first)</h3>
  <ol>
    <li><span class="step">1.</span> In the first tab, set
        <b>Transport = UDP</b>.</li>
    <li><span class="step">2.</span> <b>Bind address</b> = <code>0.0.0.0</code>,
        <b>Bind port</b> = <code>12000</code>. Leave Remote host/port blank.</li>
    <li><span class="step">3.</span> Click <b>Connect</b>. The status dot goes
        <span class="ok">green</span> — it is now listening on port 12000.</li>
    <li><span class="step">4.</span> Make sure the data view is on <b>ASCII</b> +
        <b>Line</b> so sentences are readable.</li>
  </ol>

  <h3 class="hex">Set up Tab A — the simulated device</h3>
  <ol>
    <li><span class="step">5.</span> Open a new tab (<kbd>Ctrl+N</kbd> or
        <b>+</b>). Set <b>Transport = UDP</b>.</li>
    <li><span class="step">6.</span> <b>Bind port</b> = <code>0</code> (any free
        port), <b>Remote host</b> = <code>127.0.0.1</code>,
        <b>Remote port</b> = <code>12000</code> — i.e. aim it at Tab&nbsp;B.</li>
    <li><span class="step">7.</span> Click <b>Connect</b>.</li>
    <li><span class="step">8.</span> Expand <b>▸ Simulator (file playback)</b>
        above the Send bar.</li>
    <li><span class="step">9.</span> Click <b>Load…</b> and choose a sentence
        file, or make one first (see below). Set <b>End = CRLF</b>,
        <b>Interval = 1000 ms</b>, and check <b>Loop</b>.</li>
    <li><span class="step">10.</span> Press <b class="accent">Play</b>.</li>
  </ol>

  <p><b>Result:</b> switch to <b>Tab B</b> — one line appears every second, each
     timestamped, NMEA sentences flagged with <span class="ok">&#10003;</span>.
     The <b>Hz</b> readout shows ~1.0 and <b>RX</b> climbs. You have sent a
     simulated string from one tab and received it on another.</p>

  <p class="muted"><b>Need a quick test file?</b> Create
     <code>~/woodterm_protocols/test.txt</code> with a few lines, e.g.:</p>
  <pre>$GPGGA,123519,4807.038,N,01131.000,E,1,08,0.9,545.4,M,46.9,M,,*47
$GPRMC,123519,A,4807.038,N,01131.000,E,022.4,084.4,230394,003.1,W*6A
HELLO WOOD TERM</pre>
  <p class="muted">Then use <b>Load…</b> (or <b>Refresh</b> the Protocol
     dropdown) in Tab A to pick it.</p>
  <p class="tip">To watch the same feed reach the whole network instead of one
     tab, set Tab A's Remote host to a broadcast address (and tick <b>Enable
     broadcast</b>) or a multicast group like <code>239.1.1.1</code>, and have
     each receiver join that group.</p>
</section>

<section id="walk2" class="doc">
  <h2>12 · Walkthrough: quick manual loopback</h2>
  <p>Same idea, but type the string by hand instead of replaying a file.</p>
  <ol>
    <li>Set up <b>Tab B</b> exactly as in steps 1–4 above (UDP, bind port
        <code>12000</code>, Connect).</li>
    <li>In <b>Tab A</b>: UDP, Remote host <code>127.0.0.1</code>, Remote port
        <code>12000</code>, Connect.</li>
    <li>In Tab A's <b>Send bar</b>, type
        <code>$GPGGA,123519,4807.038,N*47</code>, set <b>End = CRLF</b>, press
        <kbd>Enter</kbd>.</li>
    <li>The line appears instantly in <b>Tab B</b>. Toggle Tab B between
        <b>ASCII</b>, <b>HEX</b>, and <b>Mixed</b> to see each render mode, and
        try <b>HEX</b> mode in Tab A's Send bar to transmit raw bytes.</li>
    <li>Use the Send bar's <b>Repeat</b> button to stream it at a fixed
        rate.</li>
  </ol>
</section>
"""


def build_howto_html() -> str:
    """Assemble the complete standalone HTML document (CSS + JS + content)."""
    c = theme
    toc_items = "\n".join(
        f'    <li><a href="#{anchor}" class="toc-link" data-target="{anchor}">'
        f"{title}</a></li>"
        for anchor, title in _TOC
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{__app_name__} — How To &amp; User Guide</title>
<style>
  :root {{
    --bg:{c.BG}; --panel:{c.PANEL}; --accent:{c.ACCENT}; --hl:{c.HIGHLIGHT};
    --text:{c.TEXT}; --dim:{c.TEXT_DIM}; --ts:{c.TIMESTAMP};
    --ok:{c.NMEA_OK}; --fail:{c.NMEA_FAIL}; --hex:{c.HEX};
  }}
  * {{ box-sizing:border-box; }}
  body {{
    margin:0; background:var(--bg); color:var(--text);
    font-family:"Segoe UI",system-ui,Arial,sans-serif; font-size:16px;
    line-height:1.5;
  }}
  header {{
    position:sticky; top:0; z-index:10; background:var(--panel);
    border-bottom:1px solid var(--accent); padding:14px 28px;
  }}
  header h1 {{ margin:0 0 8px; font-size:22px; }}
  header .ver {{ color:var(--dim); font-size:13px; }}
  #search {{
    width:100%; max-width:520px; margin-top:10px; padding:9px 12px;
    background:var(--bg); color:var(--text); border:1px solid var(--accent);
    border-radius:6px; font-size:15px;
  }}
  #search:focus {{ outline:none; border-color:var(--hl); }}
  #count {{ color:var(--dim); font-size:13px; margin-left:10px; }}
  .layout {{ display:flex; align-items:flex-start; }}
  nav {{
    position:sticky; top:118px; align-self:flex-start; flex:0 0 300px;
    padding:22px 18px; max-height:calc(100vh - 130px); overflow:auto;
  }}
  nav h3 {{ color:var(--ts); margin:0 0 8px; font-size:14px;
            text-transform:uppercase; letter-spacing:.05em; }}
  nav ul {{ list-style:none; margin:0; padding:0; }}
  nav li {{ margin:2px 0; }}
  nav a {{ color:var(--text); text-decoration:none; display:block;
           padding:6px 10px; border-radius:5px; font-size:14px; }}
  nav a:hover {{ background:var(--accent); }}
  nav a.hidden {{ display:none; }}
  main {{ flex:1 1 auto; padding:22px 36px 80px; max-width:900px; }}
  section.doc {{ margin-bottom:34px; scroll-margin-top:130px; }}
  section.hidden {{ display:none; }}
  h2 {{ color:var(--ts); border-bottom:1px solid var(--accent);
        padding-bottom:6px; font-size:21px; }}
  h3 {{ color:var(--hex); margin-bottom:4px; font-size:17px; }}
  a {{ color:var(--ts); }}
  code {{ color:var(--ok); font-family:Consolas,"Courier New",monospace;
          background:rgba(255,255,255,.04); padding:1px 5px; border-radius:3px; }}
  pre {{ background:var(--panel); border:1px solid var(--accent);
         border-radius:6px; padding:12px 14px; overflow:auto; color:var(--ok);
         font-family:Consolas,monospace; font-size:14px; }}
  kbd {{ background:var(--accent); border-radius:4px; padding:2px 7px;
         font-family:Consolas,monospace; font-size:13px; color:var(--text);
         border:1px solid #0009; }}
  table {{ border-collapse:collapse; width:100%; margin:10px 0; }}
  td, th {{ border:1px solid var(--accent); padding:7px 11px; text-align:left;
            vertical-align:top; font-size:15px; }}
  th {{ color:var(--dim); background:var(--panel); }}
  ol, ul {{ padding-left:22px; }}
  li {{ margin:4px 0; }}
  .tip {{ background:var(--panel); border-left:4px solid var(--hl);
          padding:9px 14px; border-radius:0 6px 6px 0; }}
  .muted {{ color:var(--dim); }}
  .accent {{ color:var(--hl); }}
  .ok {{ color:var(--ok); }}
  .fail {{ color:var(--fail); }}
  .hex {{ color:var(--hex); }}
  .ts {{ color:var(--ts); }}
  .step {{ color:var(--hl); font-weight:bold; }}
  mark {{ background:var(--hl); color:#fff; border-radius:2px; padding:0 1px; }}
  #noresults {{ display:none; color:var(--dim); font-style:italic;
                padding:20px 0; }}
  footer {{ color:var(--dim); font-size:13px; padding:20px 36px 40px;
            border-top:1px solid var(--accent); }}
  @media (max-width:780px) {{ nav {{ display:none; }} }}
</style>
</head>
<body>
<header>
  <h1>{__app_name__} — How To &amp; User Guide</h1>
  <div class="ver">Version {__version__} · Serial + network terminal for
    offshore survey device testing.</div>
  <input id="search" type="search" placeholder="Search the guide…  (or use Ctrl+F)"
         autocomplete="off" aria-label="Search">
  <span id="count"></span>
</header>
<div class="layout">
  <nav>
    <h3>Contents</h3>
    <ul>
{toc_items}
    </ul>
  </nav>
  <main>
    <div id="noresults">No sections match your search.</div>
{_sections()}
  </main>
</div>
<footer>{__app_name__} {__version__} — generated guide. Tip: bookmark this page or
  reopen it any time from <i>Help → How To / User Guide</i>.</footer>

<script>
(function () {{
  const search = document.getElementById('search');
  const count = document.getElementById('count');
  const noResults = document.getElementById('noresults');
  const sections = Array.from(document.querySelectorAll('section.doc'));
  const tocLinks = Array.from(document.querySelectorAll('.toc-link'));

  // Cache the original HTML of each section for un-highlighting.
  sections.forEach(s => {{ s.dataset.html = s.innerHTML; }});

  function clearMarks() {{
    sections.forEach(s => {{ s.innerHTML = s.dataset.html; }});
  }}

  // Wrap matches in <mark> within text nodes only (never touches tags).
  function highlight(section, term) {{
    const walker = document.createTreeWalker(section, NodeFilter.SHOW_TEXT, null);
    const targets = [];
    let node;
    const lower = term.toLowerCase();
    while ((node = walker.nextNode())) {{
      if (node.nodeValue.toLowerCase().includes(lower)) targets.push(node);
    }}
    targets.forEach(textNode => {{
      const frag = document.createDocumentFragment();
      const text = textNode.nodeValue;
      let i = 0, idx;
      const low = text.toLowerCase();
      while ((idx = low.indexOf(lower, i)) !== -1) {{
        if (idx > i) frag.appendChild(document.createTextNode(text.slice(i, idx)));
        const m = document.createElement('mark');
        m.textContent = text.slice(idx, idx + term.length);
        frag.appendChild(m);
        i = idx + term.length;
      }}
      if (i < text.length) frag.appendChild(document.createTextNode(text.slice(i)));
      textNode.parentNode.replaceChild(frag, textNode);
    }});
  }}

  function apply(term) {{
    term = term.trim();
    clearMarks();
    if (!term) {{
      sections.forEach(s => s.classList.remove('hidden'));
      tocLinks.forEach(a => a.classList.remove('hidden'));
      count.textContent = '';
      noResults.style.display = 'none';
      return;
    }}
    const lower = term.toLowerCase();
    let shown = 0;
    sections.forEach(s => {{
      const hit = s.dataset.html.replace(/<[^>]+>/g, ' ').toLowerCase()
                    .includes(lower);
      s.classList.toggle('hidden', !hit);
      const link = tocLinks.find(a => a.dataset.target === s.id);
      if (link) link.classList.toggle('hidden', !hit);
      if (hit) {{ shown++; highlight(s, term); }}
    }});
    count.textContent = shown + ' section' + (shown === 1 ? '' : 's') + ' match';
    noResults.style.display = shown ? 'none' : 'block';
  }}

  let t;
  search.addEventListener('input', e => {{
    clearTimeout(t);
    t = setTimeout(() => apply(e.target.value), 120);
  }});
  // "/" focuses the search box, Esc clears it.
  document.addEventListener('keydown', e => {{
    if (e.key === '/' && document.activeElement !== search) {{
      e.preventDefault(); search.focus();
    }} else if (e.key === 'Escape' && document.activeElement === search) {{
      search.value=''; apply('');
    }}
  }});
}})();
</script>
</body>
</html>
"""


def open_howto(parent: Optional[QWidget] = None) -> None:
    """Write the guide to a temp file and open it in the default browser."""
    try:
        _HOWTO_PATH.write_text(build_howto_html(), encoding="utf-8")
    except OSError as exc:
        QMessageBox.warning(
            parent, "How To",
            f"Couldn't write the guide file:\n{exc}",
        )
        return
    if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(_HOWTO_PATH))):
        QMessageBox.information(
            parent, "How To",
            f"The guide was saved to:\n{_HOWTO_PATH}\n\nOpen it in a browser.",
        )
