#!/usr/bin/env python3
"""Patch 029: restore tool frames on refresh + scroll expanded frame into view +
   scope autoscroll so it doesn't fire on in-place tool toggles. Supersedes reverted 028."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
TGT  = ROOT/"frontend/src/components/workshop/AutopilotPanel.tsx"
BAK  = ROOT/"docs/.bak/AutopilotPanel.tsx.pre029.bak"
CHK="\u2713"; DRY="--dry-run" in sys.argv; REV="--revert" in sys.argv
def abort(m): print("ABORT (nothing written): " + m); sys.exit(1)
if REV:
    if not BAK.exists(): abort("no .bak at %s" % BAK)
    TGT.write_text(BAK.read_text(encoding="utf-8"), encoding="utf-8")
    print("REVERTED - AutopilotPanel.tsx from %s" % BAK.name); sys.exit(0)
src = TGT.read_text(encoding="utf-8")
EDITS = [
    ("  // patch023: restore durable conversation on mount (survives browser refresh)\n"
     "  useEffect(() => {\n"
     "    fetch(`${AP_BASE}/history`)\n"
     "      .then(r => r.json())\n"
     "      .then(d => {\n"
     "        const hist: Message[] = [];\n"
     "        let i = 0;\n"
     "        for (const m of (d.history ?? [])) {\n"
     "          if ((m.role === \"user\" || m.role === \"assistant\") && (m.content ?? \"\").trim()) {\n"
     "            hist.push({ id: `hist-${i++}`, role: m.role, content: m.content });\n"
     "          }\n"
     "        }\n"
     "        if (hist.length) setMessages(hist);\n"
     "      })\n"
     "      .catch(() => {});\n"
     "  }, []);\n",
     "  // patch029: restore durable conversation on mount, INCLUDING tool frames\n"
     "  useEffect(() => {\n"
     "    fetch(`${AP_BASE}/history`)\n"
     "      .then(r => r.json())\n"
     "      .then(d => {\n"
     "        const hist: Message[] = [];\n"
     "        const calls: Record<string, { name: string; args: any }> = {};\n"
     "        let i = 0;\n"
     "        for (const m of (d.history ?? [])) {\n"
     "          if (m.role === \"user\" && (m.content ?? \"\").trim()) {\n"
     "            hist.push({ id: `h${i++}`, role: \"user\", content: m.content });\n"
     "          } else if (m.role === \"assistant\") {\n"
     "            if ((m.content ?? \"\").trim()) hist.push({ id: `h${i++}`, role: \"assistant\", content: m.content });\n"
     "            for (const tc of (m.tool_calls ?? [])) {\n"
     "              const fn = tc.function ?? {};\n"
     "              let args: any = {};\n"
     "              try { args = fn.arguments ? JSON.parse(fn.arguments) : {}; } catch {}\n"
     "              calls[tc.id] = { name: fn.name, args };\n"
     "            }\n"
     "          } else if (m.role === \"tool\") {\n"
     "            const c = calls[m.tool_call_id] ?? { name: \"tool\", args: {} };\n"
     "            let result: any = undefined;\n"
     "            try { result = m.content ? JSON.parse(m.content) : undefined; } catch { result = { output: m.content }; }\n"
     "            hist.push({ id: `h${i++}`, role: \"tool\", content: \"\",\n"
     "              toolCall: { id: m.tool_call_id, name: c.name, args: c.args, summary: \"\",\n"
     "                          result, status: result && result.error ? \"error\" : \"done\", expanded: false } });\n"
     "          }\n"
     "        }\n"
     "        if (hist.length) setMessages(hist);\n"
     "      })\n"
     "      .catch(() => {});\n"
     "  }, []);\n"),
    ("  useEffect(() => {\n"
     "    chatEndRef.current?.scrollIntoView({ behavior: \"smooth\" });\n"
     "  }, [messages]);\n",
     "  const lastMsgLen = messages.length ? (messages[messages.length - 1].content?.length ?? 0) : 0;\n"
     "  useEffect(() => {\n"
     "    chatEndRef.current?.scrollIntoView({ behavior: \"smooth\" });\n"
     "  }, [messages.length, lastMsgLen, streaming]);  // patch029: not on in-place tool toggles\n"),
    ("function MessageBubble({ msg, onToolToggle }: {\n"
     "  msg: Message;\n"
     "  onToolToggle?: (msgId: string) => void;\n"
     "}) {\n",
     "function MessageBubble({ msg, onToolToggle }: {\n"
     "  msg: Message;\n"
     "  onToolToggle?: (msgId: string) => void;\n"
     "}) {\n"
     "  const toolRef = useRef<HTMLDivElement>(null);\n"
     "  const toolExpanded = msg.role === \"tool\" && !!msg.toolCall?.expanded;\n"
     "  useEffect(() => {\n"
     "    if (toolExpanded) toolRef.current?.scrollIntoView({ block: \"nearest\", behavior: \"smooth\" });\n"
     "  }, [toolExpanded]);\n"),
    ("      <div className=\"ap-msg ap-msg--tool\">\n"
     "        <ToolFrame frame={msg.toolCall} onToggle={() => onToolToggle?.(msg.id)} />\n"
     "      </div>\n",
     "      <div ref={toolRef} className=\"ap-msg ap-msg--tool\">\n"
     "        <ToolFrame frame={msg.toolCall} onToggle={() => onToolToggle?.(msg.id)} />\n"
     "      </div>\n"),
]
for old, new in EDITS:
    n = src.count(old)
    if n != 1: abort("anchor x%d (want 1): %r" % (n, old.strip()[:46]))
    src = src.replace(old, new, 1)
if DRY:
    print("would: restore tool frames + scroll-frame-into-view on expand + scope autoscroll (4 edits)")
    print(CHK + " DRY RUN OK"); sys.exit(0)
BAK.parent.mkdir(parents=True, exist_ok=True)
BAK.write_text(TGT.read_text(encoding="utf-8"), encoding="utf-8")
TGT.write_text(src, encoding="utf-8")
print("APPLIED - tool-frame restore + expand-into-view + scoped autoscroll (.bak -> %s)" % BAK.name)
