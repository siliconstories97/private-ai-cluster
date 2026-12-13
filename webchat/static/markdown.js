// A small, safe Markdown renderer for the model's answers.
//
// Models write Markdown: **bold**, `code`, lists, ```code blocks```.
// This turns that text into page elements. It never uses innerHTML: every
// piece of text becomes a text node, so anything that looks like HTML or a
// script in an answer is shown as plain characters and never runs.
//
// It handles: paragraphs, # headings, - and 1. lists, > quotes, --- lines,
// ``` code blocks (also while one is still being written), and inside a line
// **bold**, *italic*, `code` and [links](https://...).
// Markdown and HTML code blocks get a Preview button.

(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  // Inline formatting inside one line or paragraph.
  const INLINE = /(`[^`\n]+`)|(\*\*[^*\n]+\*\*|__[^_\n]+__)|(\*[^*\s][^*\n]*\*|_[^_\s][^_\n]*_)|(\[[^\]\n]+\]\([^)\s]+\))/g;

  function inline(parent, text) {
    let last = 0;
    for (const m of text.matchAll(INLINE)) {
      if (m.index > last) parent.append(text.slice(last, m.index));
      const t = m[0];
      if (m[1]) parent.append(el("code", "", t.slice(1, -1)));
      else if (m[2]) inline(parent.appendChild(el("strong")), t.slice(2, -2));
      else if (m[3]) inline(parent.appendChild(el("em")), t.slice(1, -1));
      else {
        const [, label, href] = t.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
        // Only real web links. "javascript:" and other tricks stay plain text.
        if (/^https?:\/\//i.test(href)) {
          const a = el("a", "", label);
          a.href = href;
          a.target = "_blank";
          a.rel = "noopener noreferrer";
          parent.append(a);
        } else parent.append(t);
      }
      last = m.index + t.length;
    }
    if (last < text.length) parent.append(text.slice(last));
  }

  // Which kind of preview a code block can have: "md", "html" or none.
  function previewKind(lang, code) {
    const l = (lang || "").toLowerCase();
    if (l === "md" || l === "markdown") return "md";
    if (l === "html" || l === "htm" || l === "xhtml") return "html";
    if (!l && /^\s*(<!doctype html|<html[\s>])/i.test(code)) return "html";
    return "";
  }

  // HTML preview inside a locked box (a "sandboxed iframe"). With an empty
  // sandbox attribute the preview cannot run scripts, cannot open pop-ups or
  // send forms, and counts as a separate, unknown website, so it can't read
  // this page, your login cookie or your chat. The page's security rules
  // (Content-Security-Policy) also apply inside it, so it can't load images
  // or files from the internet either.
  function htmlPreview(code) {
    const f = document.createElement("iframe");
    f.setAttribute("sandbox", "");
    f.setAttribute("referrerpolicy", "no-referrer");
    f.title = "HTML preview";
    f.className = "html-preview";
    f.srcdoc = code;
    return f;
  }

  function codeBlock(lang, code, onCopy) {
    const box = el("div", "code-block");
    const head = el("div", "code-head");
    head.append(el("span", "", lang || "code"));
    const tools = el("div", "code-tools");
    const kind = previewKind(lang, code);
    const pre = el("pre");
    pre.append(el("code", "", code));
    if (kind) {
      const prev = el("button", "", "Preview");
      prev.type = "button";
      let view = null; // the preview, made the first time it is opened
      prev.onclick = () => {
        const showing = box.classList.toggle("previewing");
        prev.textContent = showing ? "Code" : "Preview";
        if (showing && !view) {
          view = kind === "html" ? htmlPreview(code) : el("div", "md md-preview");
          if (kind === "md") view.append(render(code, onCopy));
          box.append(view);
        }
      };
      tools.append(prev);
    }
    const btn = el("button", "", "Copy");
    btn.type = "button";
    btn.onclick = () => onCopy(code, btn);
    tools.append(btn);
    head.append(tools);
    box.append(head, pre);
    return box;
  }

  // Turn Markdown text into a DocumentFragment.
  function render(src, onCopy) {
    const out = document.createDocumentFragment();
    const lines = src.replace(/\r\n?/g, "\n").split("\n");
    let i = 0;
    let para = [];

    const flush = () => {
      if (!para.length) return;
      const p = el("p");
      para.forEach((line, n) => {
        if (n) p.append(el("br"));
        inline(p, line);
      });
      out.append(p);
      para = [];
    };

    while (i < lines.length) {
      const line = lines[i];
      let m;

      if ((m = line.match(/^\s*```\s*([\w+#.-]*)/))) {
        // Code block: everything until the closing ```, or the end of the
        // text if the model is still writing it.
        flush();
        const body = [];
        i++;
        while (i < lines.length && !/^\s*```\s*$/.test(lines[i])) body.push(lines[i++]);
        i++;
        out.append(codeBlock(m[1], body.join("\n"), onCopy));
        continue;
      }
      if (!line.trim()) { flush(); i++; continue; }
      if ((m = line.match(/^(#{1,6})\s+(.*)$/))) {
        flush();
        const h = el("h" + Math.min(m[1].length, 3));
        inline(h, m[2].replace(/\s+#+\s*$/, ""));
        out.append(h);
        i++;
        continue;
      }
      if (/^\s*([-*_])(\s*\1){2,}\s*$/.test(line)) { flush(); out.append(el("hr")); i++; continue; }
      if (/^\s*>/.test(line)) {
        flush();
        const q = el("blockquote");
        const body = [];
        while (i < lines.length && /^\s*>/.test(lines[i])) body.push(lines[i++].replace(/^\s*>\s?/, ""));
        q.append(render(body.join("\n"), onCopy));
        out.append(q);
        continue;
      }
      if ((m = line.match(/^\s*([-*+]|\d+[.)])\s+/))) {
        flush();
        const ordered = /\d/.test(m[1]);
        const list = el(ordered ? "ol" : "ul");
        if (ordered && parseInt(m[1], 10) !== 1) list.start = parseInt(m[1], 10);
        const item = ordered ? /^\s*\d+[.)]\s+(.*)$/ : /^\s*[-*+]\s+(.*)$/;
        while (i < lines.length) {
          const im = lines[i].match(item);
          if (im) {
            inline(list.appendChild(el("li")), im[1]);
          } else if (/^\s{2,}\S/.test(lines[i]) && list.lastChild) {
            // An indented line continues the previous item.
            list.lastChild.append(el("br"));
            inline(list.lastChild, lines[i].trim());
          } else break;
          i++;
        }
        out.append(list);
        continue;
      }
      para.push(line);
      i++;
    }
    flush();
    return out;
  }

  window.renderMarkdown = render;
})();
