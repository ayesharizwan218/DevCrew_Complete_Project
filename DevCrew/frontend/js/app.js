const page = document.body.dataset.page, main = document.querySelector("main");
const NAMES = {requirements:"Requirements & Planning Agent",architecture:"Design / Architect Agent",development:"Development Agent",qa:"Quality Assurance & Delivery Agent"};
const FILE = {requirements:"requirements",architecture:"architect",development:"development",qa:"qa"};
const NAV = [["index","Home"],["signin","Sign in"],["dashboard","Dashboard"],["create-project","New project"],["workflow","Orchestrator"],["requirements","Requirements"],["architect","Architect"],["development","Development"],["qa","Quality assurance"],["deliverables","Deliverables"],["technology-stack","Technology stack"]];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const badge = s => `<span class="badge ${s}">${s}</span>`;
const qs = new URLSearchParams(location.search);
const pid = qs.get("id") || localStorage.pid || "";
if (qs.get("id")) localStorage.pid = pid;
let authConfigured = false;
let authConfigState = {clientConfigured:false, adminConfigured:false};
let authSession = null;

function renderNav() {
  const account = authSession?.currentUser
    ? `<p class="nav-account">${esc(authSession.currentUser.email || "Signed in")}</p><button id="signout" type="button">Sign out</button>`
    : "";
  document.querySelector("nav").innerHTML = "<b>Dev Crew</b>" + NAV.map(([f,n]) => `<a class="${f===page?"on":""}" href="${f}.html">${n}</a>`).join("") + account;
  on("signout", async () => {
    await authSession.signOut();
    localStorage.removeItem("pid");
    location.replace("signin.html");
  });
}

async function api(path, method="GET", body) {
  const headers = {"Content-Type":"application/json"};
  if (authSession?.currentUser) headers.Authorization = `Bearer ${await authSession.currentUser.getIdToken()}`;
  const r = await fetch("/api/"+path, {method, headers, body: body && JSON.stringify(body)});
  const d = await r.json();
  if (!r.ok) throw Error(typeof d.detail === "string" ? d.detail : "Check the form fields.");
  return d;
}
async function downloadFromApi(path, filename) {
  const headers = {};
  if (authSession?.currentUser) headers.Authorization = `Bearer ${await authSession.currentUser.getIdToken()}`;
  const r = await fetch(path, {headers});
  if (!r.ok) {
    const d = await r.json();
    throw Error(typeof d.detail === "string" ? d.detail : "Download failed.");
  }
  const url = URL.createObjectURL(await r.blob()), a = document.createElement("a");
  a.href = url; a.download = filename; a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
const h = (title, html) => main.innerHTML = `<h1>${title}</h1>${html}`;
const on = (id, fn) => { const el = document.getElementById(id); if (el) el.onclick = async () => {
  el.disabled = true; const t = el.textContent; el.textContent = "Working…";
  try { await fn(); } catch (e) { alert(e.message); }
  el.disabled = false; el.textContent = t; }; };
main.addEventListener("click", event => {
  const link = event.target.closest("a[data-api-path]");
  if (!link) return;
  event.preventDefault();
  downloadFromApi(link.dataset.apiPath, link.dataset.apiFilename).catch(e => alert(e.message));
});
const download = (name, text) => { const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text])); a.download = name; a.click(); };
const doc = (p, s) => `# ${p.title}: ${NAMES[s]}\nStatus: ${p.outputs[s].status}\n\n${p.outputs[s].content}`;
const links = s => ["pdf","docx"].map(f => {
  const path = `/api/projects/${pid}/export/${f}${s?"?stage="+s:""}`;
  return `<a class="btn" href="${path}" data-api-path="${path}" data-api-filename="devcrew-${s||"all"}.${f}">${f==="pdf"?"PDF":"Word"}${s?"":" (all)"}</a>`;
}).join("");
const codeLink = () => {
  const path = `/api/projects/${pid}/code.zip`;
  return `<a class="btn" href="${path}" data-api-path="${path}" data-api-filename="devcrew-code.zip">Code files (.zip)</a>`;
};

function load(tag, props) { return new Promise((ok, no) => { const e = Object.assign(document.createElement(tag), props, {onload:ok, onerror:() => no(Error("Highlighting needs internet."))}); document.head.append(e); }); }
async function highlight(text) {
  const found = [...text.matchAll(/^```([^\n]*)\n([\s\S]*?)^```/gm)].filter(b => !b[1].startsWith("mermaid"));
  if (!found.length) return;
  document.getElementById("diagrams").innerHTML = found.map(b => `<div class="card"><b>${esc(b[1].split("path=")[1] || b[1])}</b><pre><code class="language-${esc(b[1].split(" ")[0])}">${esc(b[2])}</code></pre></div>`).join("");
  const cdn = "https://cdnjs.cloudflare.com/ajax/libs/highlight.js/11.9.0/";
  await load("link", {rel:"stylesheet", href:cdn+"styles/github.min.css"});
  await load("script", {src:cdn+"highlight.min.js"});
  document.querySelectorAll("#diagrams code").forEach(c => hljs.highlightElement(c));
}
const done = p => Object.values(p.outputs).filter(o => o.status === "approved").length;

async function diagrams(text) {
  const blocks = [...text.matchAll(/```mermaid\n([\s\S]*?)```/g)];
  if (!blocks.length) return;
  const box = document.getElementById("diagrams");
  box.innerHTML = blocks.map(b => `<div class="card mermaid">${esc(b[1])}</div>`).join("");
  const m = (await import("https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.esm.min.mjs")).default;
  m.initialize({startOnLoad:false, securityLevel:"strict"}); await m.run({querySelector:".mermaid"});
}

async function agent(stage) {
  const p = await api("projects/"+pid), o = p.outputs[stage];
  h(NAMES[stage], `<div class="card"><h3>Input: ${esc(p.title)}</h3><p>${esc(p.description)}</p><p>Users: ${esc(p.users)}<br>Features: ${esc(p.features)}<br>Constraints: ${esc(p.constraints)}</p></div>
  <div class="card">${badge(o.status)} <span class="note">${stage==="development"?"Starter code and drafts only.":stage==="qa"?"Test cases are not executed automatically.":""}</span><p>${esc(o.error)}</p>
  <textarea id="text" rows="18" placeholder="No output yet">${esc(o.content)}</textarea>
  <button id="gen">${o.content?"Regenerate":"Generate"}</button><button id="save">Save edits</button><button id="ok">Approve</button><button id="copy">Copy</button><button id="dl">Markdown</button>${o.content?links(stage):""}${o.content&&stage==="development"?codeLink():""}<p class="note">PDF, Word and code downloads use the last saved version.</p></div><div id="diagrams"></div>`);
  const text = () => document.getElementById("text").value;
  const act = (id, path, method, body) => on(id, async () => { try { await api(`projects/${pid}/agents/${stage}${path}`, method, body && body()); } finally { await agent(stage); } });
  act("gen", "/generate", "POST"); act("save", "", "PUT", () => ({content:text()}));
  on("ok", async () => { if (text() !== o.content) throw Error("Save your edits before approving."); await api(`projects/${pid}/agents/${stage}/approve`, "POST"); await agent(stage); });
  on("copy", () => navigator.clipboard.writeText(text()));
  on("dl", () => download(stage+".md", doc(p, stage)));
  await (stage==="development" ? highlight(o.content) : diagrams(o.content));
}

const views = {
  async index() {
    h("Transforming Software Ideas into Structured Development Workflows", `<p>Dev Crew coordinates AI agents to support requirements, design, development and QA. You review and approve each stage.</p><a class="btn" href="create-project.html">Create project</a>
    <div class="grid">${["Main Orchestrator Agent",...Object.values(NAMES)].map(n=>`<div class="card">${n}</div>`).join("")}</div><p class="note">Dev Crew, Final Year Project, Riphah College of Computing</p>`);
  },
  signin() {
    if (!authConfigured) {
      const missing = [
        !authConfigState.clientConfigured && "Firebase web settings",
        !authConfigState.adminConfigured && "Firebase Admin service-account credentials",
      ].filter(Boolean);
      h("Sign in", `<div class="card"><b>Authentication setup is incomplete.</b><p>Configure ${esc(missing.join(" and "))} in the environment, then reload this page. See the Firebase Authentication section in the README.</p></div>`);
      return;
    }

    let mode = "signin";
    const renderForm = () => {
      const create = mode === "signup";
      h(create ? "Create account" : "Sign in", `<div class="card"><form id="auth-form">
        <label>Email<input name="email" type="email" autocomplete="email" required></label>
        <label>Password<input name="password" type="password" autocomplete="${create?"new-password":"current-password"}" minlength="6" required></label>
        <p id="auth-error" class="auth-error" role="alert"></p>
        <button type="submit">${create?"Create account":"Sign in"}</button>
      </form><button id="toggle-auth" type="button">${create?"Already have an account? Sign in":"Create an account"}</button>
      ${create?"":'<button id="reset-password" type="button">Reset password</button>'}</div>`);
      document.getElementById("auth-form").onsubmit = async event => {
        event.preventDefault();
        const form = event.currentTarget;
        const button = form.querySelector('button[type="submit"]');
        button.disabled = true;
        button.textContent = create ? "Creating account…" : "Signing in…";
        const email = form.elements.email.value.trim(), password = form.elements.password.value;
        try {
          if (create) await authSession.createAccount(email, password);
          else await authSession.signIn(email, password);
          location.replace("dashboard.html");
        } catch (error) {
          const messages = {
            "auth/email-already-in-use":"An account with this email already exists.",
            "auth/invalid-credential":"Email or password is incorrect.",
            "auth/weak-password":"Choose a stronger password (at least 6 characters).",
            "auth/too-many-requests":"Too many attempts. Try again later.",
            "auth/network-request-failed":"Could not reach Firebase. Check your connection.",
          };
          document.getElementById("auth-error").textContent = messages[error.code] || error.message;
          button.disabled = false;
          button.textContent = create ? "Create account" : "Sign in";
        }
      };
      document.getElementById("toggle-auth").onclick = () => {
        mode = create ? "signin" : "signup";
        renderForm();
      };
      on("reset-password", async () => {
        const email = document.querySelector('#auth-form [name="email"]').value.trim();
        if (!email) throw Error("Enter your email address first.");
        await authSession.sendPasswordResetEmail(email);
        alert("If an account exists for that email, Firebase will send a password-reset link.");
      });
    };
    renderForm();
  },
  async dashboard() {
    const all = await api("projects"), complete = all.filter(p=>done(p)===4).length;
    const review = all.flatMap(p=>Object.values(p.outputs)).filter(o=>o.status==="draft").length;
    h("Welcome to your dashboard", `<div class="grid">${[["Total projects",all.length],["Completed",complete],["In progress",all.length-complete],["Pending reviews",review]].map(([a,b])=>`<div class="card">${a}<h2>${b}</h2></div>`).join("")}</div>
    <a class="btn" href="create-project.html">Create new project</a>${all.sort((a,b)=>b.created.localeCompare(a.created)).map(p=>`<div class="card"><b>${esc(p.title)}</b><progress max="4" value="${done(p)}"></progress>
    <a class="btn" href="workflow.html?id=${p.id}">Open</a><a class="btn" href="create-project.html?edit=${p.id}">Edit</a><button id="x${p.id}">Delete</button></div>`).join("") || "<p>No projects yet.</p>"}`);
    all.forEach(p => on("x"+p.id, async () => { if (!confirm("Delete this project?")) return; await api("projects/"+p.id,"DELETE"); if (localStorage.pid===p.id) localStorage.removeItem("pid"); await views.dashboard(); }));
  },
  async "create-project"() {
    const edit = qs.get("edit"), p = edit ? await api("projects/"+edit) : {};
    const field = (k,l,req=true) => `<label>${l}<input name="${k}" value="${esc(p[k])}" ${req?"required":""}></label>`;
    h(edit?"Edit project":"Create new project", `<form class="card">${field("title","Project title")}<label>Description / idea (10+ characters)<textarea name="description" minlength="10" required>${esc(p.description)}</textarea></label>
    ${field("type","Project type")}${field("users","Target users")}${field("features","Main features")}${field("constraints","Constraints",false)}
    <label>Input language<select name="language">${["English","Urdu","Roman Urdu"].map(l=>`<option ${l===p.language?"selected":""}>${l}</option>`).join("")}</select></label><button>Submit project</button><a href="dashboard.html">Cancel</a></form>`);
    main.querySelector("form").onsubmit = async e => { e.preventDefault(); const b = e.submitter; b.disabled = true; b.textContent = "Submitting…";
      try { const r = await api(edit?"projects/"+edit:"projects", edit?"PUT":"POST", Object.fromEntries(new FormData(e.target))); alert("Project saved."); location = "workflow.html?id="+r.id; }
      catch (x) { alert(x.message); b.disabled = false; b.textContent = "Submit project"; } };
  },
  async workflow() {
    const p = await api("projects/"+pid), s = await api("status");
    const current = Object.keys(NAMES).find(k=>p.outputs[k].status!=="approved");
    h("Main Orchestrator", `<p>${esc(p.title)}. Database: ${s.database}. AI: ${s.ai?"configured":"not configured"}.</p><progress max="4" value="${done(p)}"></progress><p>Current stage: ${current?NAMES[current]:"Final deliverables"}</p>
    <div class="flow">${Object.entries(NAMES).map(([k,n])=>`<div class="card"><b>${n}</b> ${badge(p.outputs[k].status)}<p>${esc(p.outputs[k].error)}</p><a class="btn" href="${FILE[k]}.html">Open</a></div>`).join("")}</div>
    <div class="card"><h3>Activity history</h3>${p.history.map(x=>`<div>${new Date(x.at).toLocaleString()}: ${esc(x.text)}</div>`).join("")}</div>`);
  },
  requirements: () => agent("requirements"), architect: () => agent("architecture"), development: () => agent("development"), qa: () => agent("qa"),
  async deliverables() {
    const p = await api("projects/"+pid);
    h("Final deliverables", `${Object.values(p.outputs).some(o=>o.content)?links(""):""}${p.outputs.development.content?codeLink():""}<button id="all">Markdown (all)</button>${Object.entries(NAMES).map(([k,n])=>{const o=p.outputs[k];return `<div class="card"><b>${n}</b> ${badge(o.status)}
    ${o.content?`<details><summary>View document (${o.versions.length} version(s))</summary><pre>${esc(o.content)}</pre>${o.versions.map((v,i)=>`<details><summary>Version ${i+1}, ${new Date(v.at).toLocaleString()}</summary><pre>${esc(v.content)}</pre></details>`).join("")}</details><a class="btn" href="${FILE[k]}.html">Edit</a><button id="c${k}">Copy</button><button id="d${k}">Markdown</button>${links(k)}`:"<p>Pending: not generated yet.</p>"}</div>`}).join("")}`);
    const ready = Object.keys(NAMES).filter(k=>p.outputs[k].content);
    ready.forEach(k => { on("c"+k, () => navigator.clipboard.writeText(p.outputs[k].content)); on("d"+k, () => download(k+".md", doc(p,k))); });
    on("all", () => { if (!ready.length) throw Error("Nothing to download yet."); download("project-documentation.md", ready.map(k=>doc(p,k)).join("\n\n---\n\n")); });
  },
  "technology-stack"() {
    h("Technology stack", `<div class="grid">${[["HTML, CSS, JavaScript","Frontend. In use."],["Python, FastAPI","Backend. In use."],["Firebase Authentication and Firestore","Sign-in and per-user project storage. Requires Firebase setup."],["n8n","Orchestration webhook. Needs setup."],["Shared LLM API","One provider. Needs an API key."],["Pytest","Automated tests."],["VS Code, Git, GitHub","Development tools."]].map(([a,b])=>`<div class="card"><b>${a}</b><p>${b}</p></div>`).join("")}</div>`);
  }
};
const needsProject = ["workflow","requirements","architect","development","qa","deliverables"].includes(page);
const protectedPages = ["dashboard","create-project","workflow","requirements","architect","development","qa","deliverables"];

async function start() {
  try {
    const response = await fetch("/api/auth/config");
    const configResult = await response.json();
    if (!response.ok) throw Error("Could not load authentication configuration.");
    authConfigState = configResult;
    authConfigured = configResult.configured && configResult.adminConfigured;
    if (authConfigured) {
      const {connectFirebase} = await import("./firebase-auth.js");
      authSession = await connectFirebase(configResult.config);
    }
    renderNav();
    if (protectedPages.includes(page) && !authConfigured) {
      h("Authentication setup required", `<p>Sign-in is not available until Firebase Authentication is configured.</p><a class="btn" href="signin.html">Authentication setup</a>`);
      return;
    }
    if (protectedPages.includes(page) && !authSession.currentUser) {
      location.replace("signin.html");
      return;
    }
    if (page === "signin" && authSession?.currentUser) {
      location.replace("dashboard.html");
      return;
    }
    if (needsProject && !pid) h("No project selected", `<a class="btn" href="dashboard.html">Choose a project</a>`);
    else await views[page]();
  } catch (e) {
    h("Could not load", `<p>${esc(e.message)}</p><a class="btn" href="signin.html">Sign in</a>`);
  }
}

start();
