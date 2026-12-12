#!/usr/bin/env bun
// Harness CDP da skill verify-platform: dirige o Chromium aberto pelo launch.sh.
import { mkdirSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";

const port = Number(process.env.VERIFY_CDP_PORT ?? 9333);
const cdpBase = `http://127.0.0.1:${port}`;
const args = process.argv.slice(2);

type Pending = (message: any) => void;
const pending = new Map<number, Pending>();
let nextId = 0;

function fail(message: string): never {
  console.error(message);
  process.exit(1);
}

async function targetUrl(): Promise<string> {
  const list = (await (await fetch(`${cdpBase}/json/list`)).json()) as any[];
  const page = list.find((item) => item.type === "page");
  if (page) return page.webSocketDebuggerUrl;
  const created = (await (
    await fetch(`${cdpBase}/json/new?about:blank`, { method: "PUT" })
  ).json()) as any;
  return created.webSocketDebuggerUrl;
}

let socket: WebSocket | null = null;

async function connect(): Promise<void> {
  const url = await targetUrl().catch(() =>
    fail(`sem Chromium em ${cdpBase}. Rode helpers/launch.sh e helpers/doctor.sh.`)
  );
  socket = new WebSocket(url);
  socket.onmessage = (event) => {
    const message = JSON.parse(String(event.data));
    if (message.id && pending.has(message.id)) {
      pending.get(message.id)!(message);
      pending.delete(message.id);
    }
  };
  await new Promise<void>((resolve, reject) => {
    socket!.onopen = () => resolve();
    socket!.onerror = () => reject(new Error("falha ao conectar no CDP"));
  });
  socket.onerror = null;
}

function send(method: string, params: Record<string, unknown> = {}): Promise<any> {
  return new Promise((resolve, reject) => {
    const id = ++nextId;
    pending.set(id, (message) => {
      if (message.error) reject(new Error(`${method}: ${message.error.message}`));
      else resolve(message.result);
    });
    socket!.send(JSON.stringify({ id, method, params }));
  });
}

async function evaluate<T = unknown>(expression: string): Promise<T> {
  const result = await send("Runtime.evaluate", {
    expression,
    returnByValue: true,
    awaitPromise: true,
  });
  if (result.exceptionDetails) {
    const detail = result.exceptionDetails.exception?.description ?? result.exceptionDetails.text;
    throw new Error(String(detail));
  }
  return result.result.value as T;
}

async function settle(): Promise<void> {
  await evaluate(
    `new Promise((resolve) => {
      let idle = setTimeout(finish, 400);
      const hard = setTimeout(finish, 6000);
      function bump() { clearTimeout(idle); idle = setTimeout(finish, 400); }
      function finish() { observer.disconnect(); clearTimeout(idle); clearTimeout(hard); resolve(true); }
      const observer = new MutationObserver(bump);
      observer.observe(document.documentElement, { subtree: true, childList: true, attributes: true, characterData: true });
    })`
  );
}

async function waitUntil(expression: string, timeoutMs: number, label: string): Promise<void> {
  const deadline = Date.now() + timeoutMs;
  for (;;) {
    if (await evaluate<boolean>(`Boolean(${expression})`).catch(() => false)) return;
    if (Date.now() > deadline) fail(`tempo esgotado esperando ${label}`);
    await Bun.sleep(100);
  }
}

async function ready(): Promise<void> {
  await send("Page.enable");
  await send("Runtime.enable");
}

const selector = (value: string) => JSON.stringify(value);

async function main(): Promise<void> {
  const [command, ...rest] = args;
  if (!command) fail("uso: drive.ts <goto|url|text|fill|click|click-text|wait|wait-text|wait-url|shot|snapshot|eval> [args]");

  await connect();
  await ready();

  switch (command) {
    case "goto": {
      const url = rest[0] ?? fail("goto precisa de uma URL");
      await send("Emulation.setDeviceMetricsOverride", {
        width: 1280,
        height: 900,
        deviceScaleFactor: 1,
        mobile: false,
      });
      await send("Page.navigate", { url });
      await waitUntil(`document.readyState === "complete"`, 45000, `a página ${url}`);
      await settle();
      console.log(await evaluate<string>("location.href"));
      return;
    }
    case "url": {
      console.log(await evaluate<string>("location.href"));
      return;
    }
    case "text": {
      const value = await evaluate<string | null>(
        `(() => { const el = document.querySelector(${selector(rest[0] ?? "")}); return el ? el.innerText.trim() : null; })()`
      );
      if (value === null) fail(`elemento não encontrado: ${rest[0]}`);
      console.log(value);
      return;
    }
    case "fill": {
      const [target, value] = rest;
      if (!target || value === undefined) fail("fill precisa de seletor e valor");
      const apply = `(() => {
        const el = document.querySelector(${selector(target)});
        if (!el) return "missing";
        const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype
          : el instanceof HTMLSelectElement ? HTMLSelectElement.prototype
          : HTMLInputElement.prototype;
        Object.getOwnPropertyDescriptor(proto, "value").set.call(el, ${selector(value)});
        el.dispatchEvent(new Event("input", { bubbles: true }));
        el.dispatchEvent(new Event("change", { bubbles: true }));
        return "applied";
      })()`;
      // A hidratação do Svelte pode reescrever o DOM logo após o load; reaplica até o valor ficar.
      let outcome = "";
      for (let attempt = 0; attempt < 10; attempt += 1) {
        outcome = await evaluate<string>(apply);
        if (outcome === "missing") fail(`elemento não encontrado: ${target}`);
        if (attempt === 9) break;
        await Bun.sleep(150);
      }
      const current = await evaluate<string | null>(
        `(() => { const el = document.querySelector(${selector(target)}); return el ? el.value : null; })()`
      );
      if (current !== value) fail(`o valor de ${target} não ficou estável`);
      console.log(`preenchido ${target}`);
      return;
    }
    case "click": {
      const outcome = await evaluate<string>(`(() => {
        const el = document.querySelector(${selector(rest[0] ?? "")});
        if (!el) return "missing";
        if (el.disabled) return "disabled";
        el.click();
        return "clicked";
      })()`);
      if (outcome === "missing") fail(`elemento não encontrado: ${rest[0]}`);
      if (outcome === "disabled") fail(`elemento desabilitado: ${rest[0]} (preencha o formulário antes)`);
      console.log(`clicado ${rest[0]}`);
      return;
    }
    case "click-text": {
      const wanted = rest.join(" ");
      const outcome = await evaluate<string>(`(() => {
        const wanted = ${selector(wanted)}.trim();
        const candidates = Array.from(document.querySelectorAll("button, a, [role=button]"));
        const el = candidates.find((item) => (item.innerText || "").trim() === wanted);
        if (!el) return "missing";
        if (el.disabled) return "disabled";
        el.click();
        return "clicked";
      })()`);
      if (outcome === "missing") fail(`nenhum botão ou link com o texto exato: ${wanted}`);
      if (outcome === "disabled") fail(`botão desabilitado: "${wanted}" (preencha o formulário antes)`);
      console.log(`clicado "${wanted}"`);
      return;
    }
    case "wait": {
      const target = rest[0] ?? fail("wait precisa de um seletor");
      const timeout = Number(rest[1] ?? 15000);
      await waitUntil(`document.querySelector(${selector(target)})`, timeout, `o seletor ${target}`);
      console.log(`encontrado ${target}`);
      return;
    }
    case "wait-text": {
      const wanted = rest[0] ?? fail("wait-text precisa de um texto");
      const timeout = Number(rest[1] ?? 15000);
      await waitUntil(
        `document.body && document.body.innerText.includes(${selector(wanted)})`,
        timeout,
        `o texto "${wanted}"`
      );
      console.log(`texto presente: ${wanted}`);
      return;
    }
    case "wait-url": {
      const wanted = rest[0] ?? fail("wait-url precisa de um trecho");
      const timeout = Number(rest[1] ?? 15000);
      await waitUntil(
        `location.href.includes(${selector(wanted)})`,
        timeout,
        `a URL conter ${wanted}`
      );
      console.log(await evaluate<string>("location.href"));
      return;
    }
    case "shot": {
      const path = rest[0] ?? fail("shot precisa de um caminho");
      mkdirSync(dirname(path), { recursive: true });
      const { data } = await send("Page.captureScreenshot", { format: "png" });
      writeFileSync(path, Buffer.from(data, "base64"));
      console.log(path);
      return;
    }
    case "snapshot": {
      const path = rest[0] ?? fail("snapshot precisa de um caminho");
      mkdirSync(dirname(path), { recursive: true });
      const snapshot = await evaluate(`(() => {
        const labelOf = (el) =>
          el.getAttribute("aria-label") ||
          (el.labels && el.labels[0] && el.labels[0].innerText) ||
          el.getAttribute("placeholder") ||
          "";
        const controls = Array.from(document.querySelectorAll("a, input, textarea, select, button"))
          .map((el) => ({
            tag: el.tagName.toLowerCase(),
            id: el.id || null,
            name: el.getAttribute("name"),
            label: labelOf(el).replace(/\\s+/g, " ").trim().slice(0, 90),
            value: "value" in el ? el.value : null,
            text: (el.innerText || "").trim().slice(0, 90),
            href: el.getAttribute("href"),
          }))
          .filter((item) => item.id || item.label || item.text);
        return {
          url: location.href,
          title: document.title,
          body: document.body.innerText.replace(/\\n{3,}/g, "\\n\\n").trim(),
          controls,
        };
      })()`);
      writeFileSync(path, JSON.stringify(snapshot, null, 2));
      console.log(path);
      return;
    }
    case "eval": {
      const expression = rest.join(" ");
      if (!expression) fail("eval precisa de uma expressão");
      console.log(JSON.stringify(await evaluate(expression)));
      return;
    }
    default:
      fail(`comando desconhecido: ${command}`);
  }
}

await main();
socket?.close();
process.exit(0);
