import {ascii, evaluar, generar, separar} from "./motor.js";

const $ = id => document.getElementById(id);
const datos = await (await fetch("datos.json")).json();
const DNS = ["https://dns.google/resolve", "https://cloudflare-dns.com/dns-query"];
const TIPOS = {A: 1, NS: 2, MX: 15};
const LIMITE_RDAP = 20;
const pausa = ms => new Promise(r => setTimeout(r, ms));

// Todo lo que viene de terceros se pinta con textContent, nunca como HTML.
function crear(etiqueta, texto, clase) {
  const e = document.createElement(etiqueta);
  if (texto !== undefined) e.textContent = texto;
  if (clase) e.className = clase;
  return e;
}

// {estado: "ok" | "no-existe" | "error", valores}
async function consultar(dominio, tipo, turno) {
  for (let i = 0; i < DNS.length; i++) {
    const servidor = DNS[(turno + i) % DNS.length];
    try {
      const r = await fetch(`${servidor}?name=${encodeURIComponent(dominio)}&type=${tipo}`,
        {headers: {accept: "application/dns-json"}, signal: AbortSignal.timeout(6000)});
      if (!r.ok) continue;
      const j = await r.json();
      if (j.Status === 3) return {estado: "no-existe", valores: []};
      if (j.Status !== 0) continue;
      let valores = (j.Answer || []).filter(x => x.type === TIPOS[tipo]).map(x => x.data);
      if (tipo === "MX") valores = valores.map(v => v.split(" ").pop());
      valores = valores.map(v => v.replace(/\.$/, "").toLowerCase()).filter(Boolean).sort();
      return {estado: "ok", valores};
    } catch { /* se prueba con el otro servidor */ }
  }
  return {estado: "error", valores: []};
}

async function resolver(dominio, turno = 0) {
  const info = {estado: "desconocido", ns: [], a: [], mx: []};
  let fallos = 0;
  for (const tipo of ["NS", "A", "MX"]) {
    const r = await consultar(dominio, tipo, turno);
    if (r.estado === "no-existe") return {...info, estado: "libre"};
    if (r.estado === "error") fallos++;
    info[tipo.toLowerCase()] = r.valores;
  }
  if (info.ns.length || info.a.length || info.mx.length) info.estado = "registrado";
  else if (!fallos) info.estado = "libre";
  return info;
}

async function rdap(dominio) {
  const vacio = {creado: null, registrador: null, abuso: null};
  try {
    const [nombre, sufijo] = separar(datos, dominio);
    const r = await fetch(`https://rdap.org/domain/${nombre}.${sufijo}`, {signal: AbortSignal.timeout(8000)});
    if (!r.ok) return vacio;
    const j = await r.json();
    const info = {...vacio};
    for (const e of j.events || [])
      if (e.eventAction === "registration") info.creado = String(e.eventDate).slice(0, 10);
    const pendientes = [...(j.entities || [])];
    const campo = (e, n) => (e.vcardArray?.[1] || []).find(x => x[0] === n)?.[3];
    while (pendientes.length) {
      const e = pendientes.shift();
      if (e.roles?.includes("registrar")) info.registrador = campo(e, "fn") || null;
      if (e.roles?.includes("abuse")) info.abuso = campo(e, "email") || null;
      pendientes.push(...(e.entities || []));
    }
    return info;
  } catch { return vacio; }
}

async function analizar(entrada, avisar) {
  const [nombre, sufijo] = separar(datos, entrada);
  const base = `${nombre}.${sufijo}`;
  const variantes = generar(datos, base);
  const original = await resolver(base);
  const todos = [];
  let siguiente = 0;
  await Promise.all(Array.from({length: 12}, async () => {
    while (siguiente < variantes.length) {
      const i = siguiente++;
      todos.push({...variantes[i], ...await resolver(variantes[i].dominio, i)});
      avisar(`Preguntando al DNS: ${todos.length} de ${variantes.length}`);
    }
  }));

  // Terminaciones que responden a cualquier nombre.
  const comodines = {};
  const hallazgos = [];
  for (const r of todos.filter(r => r.estado === "registrado")) {
    const s = separar(datos, r.dominio)[1];
    if (!r.ns.length && !r.mx.length) {
      comodines[s] ??= (await consultar("zz" + crypto.randomUUID().replaceAll("-", "") + "." + s, "A", 0)).valores;
      if (comodines[s].length && r.a.every(ip => comodines[s].includes(ip))) continue;
    }
    hallazgos.push({...r, ...evaluar(datos, r, original)});
  }
  hallazgos.sort((x, y) => y.riesgo - x.riesgo || x.dominio.localeCompare(y.dominio));

  const cola = hallazgos.slice(0, LIMITE_RDAP);
  for (const [i, h] of cola.entries()) {
    avisar(`Fecha y registrador: ${i + 1} de ${cola.length}`);
    Object.assign(h, await rdap(h.dominio));
    Object.assign(h, evaluar(datos, h, original));
    await pausa(600);
  }
  hallazgos.sort((x, y) => y.riesgo - x.riesgo || x.dominio.localeCompare(y.dominio));
  return {dominio: base, variantes: variantes.length, hallazgos,
          sin_respuesta: todos.filter(r => r.estado === "desconocido").length};
}

function csv(informe) {
  const celda = v => {
    let t = String(Array.isArray(v) ? v.join(" ") : v ?? "").replace(/[\x00-\x1f\x7f-\x9f]/g, " ");
    if (/^[=+\-@]/.test(t)) t = "'" + t;  // que Excel no lo tome como fórmula
    return `"${t.replaceAll('"', '""')}"`;
  };
  const columnas = ["riesgo", "nivel", "dominio", "unicode", "tecnica", "creado", "registrador", "abuso", "a", "mx", "ns", "motivos"];
  return [columnas.join(","), ...informe.hallazgos.map(h => columnas.map(c => celda(h[c])).join(","))].join("\r\n");
}

function pintar(informe) {
  const zona = $("resultados");
  zona.replaceChildren();
  zona.hidden = false;
  zona.append(crear("h2", `${informe.hallazgos.length} registrados de ${informe.variantes} variantes`));
  if (informe.sin_respuesta)
    zona.append(crear("p", `${informe.sin_respuesta} sin respuesta del DNS: no se sabe si existen.`, "detalle"));
  const fila = crear("div", undefined, "fila");
  for (const [tipo, texto] of [["csv", () => csv(informe)], ["json", () => JSON.stringify(informe, null, 2)]]) {
    const b = crear("button", "Descargar " + tipo.toUpperCase());
    b.addEventListener("click", () => {
      const a = crear("a");
      a.href = URL.createObjectURL(new Blob([texto()]));
      a.download = `shivatodomain-${informe.dominio}.${tipo}`;
      a.click();
      URL.revokeObjectURL(a.href);
    });
    fila.append(b);
  }
  zona.append(fila);
  for (const h of informe.hallazgos) {
    const caja = crear("div", undefined, "hallazgo " + h.nivel);
    const info = crear("div");
    info.append(crear("div", h.dominio + (h.dominio !== h.unicode ? ` (${h.unicode})` : ""), "dominio"),
      crear("div", h.descaro, "sello"),
      crear("div", [h.tecnica, h.creado && "creado " + h.creado, h.registrador, h.abuso && "abuso: " + h.abuso].filter(Boolean).join(" · "), "detalle"),
      crear("div", h.motivos.join("; "), "detalle"));
    caja.append(crear("div", String(h.riesgo), "puntos"), info);
    zona.append(caja);
  }
}

function reto() {
  const [nombre, sufijo] = separar(datos, $("dominio").value);
  const real = `${nombre}.${sufijo}`;
  const grupos = {};
  for (const v of generar(datos, real, datos.enganosas)) (grupos[v.tecnica] ??= []).push(v);
  const azar = l => l[Math.floor(Math.random() * l.length)];
  const rondas = Array.from({length: 5}, () => {
    const falso = azar(grupos[azar(Object.keys(grupos))]);
    const opciones = Math.random() < .5 ? [real, falso.unicode] : [falso.unicode, real];
    return {opciones, real: opciones.indexOf(real), pista: datos.pistas[falso.tecnica]};
  });
  let i = 0, aciertos = 0;
  const zona = $("resultados");
  zona.hidden = false;
  const ronda = () => {
    zona.replaceChildren();
    if (i === rondas.length) return zona.append(crear("h2", `Resultado: ${aciertos}/${rondas.length}`));
    const r = rondas[i], fila = crear("div", undefined, "fila"), nota = crear("p");
    zona.append(crear("h2", `Ronda ${i + 1}: ¿cuál es el REAL?`), fila, nota);
    r.opciones.forEach((o, n) => {
      const b = crear("button", o, "dominio");
      b.addEventListener("click", () => {
        if (n === r.real) aciertos++;
        [...fila.children].forEach(x => x.disabled = true);
        nota.textContent = (n === r.real ? "¡Bien! " : "¡Te tumbaron! ") + "El falso: " + r.pista + ".";
        const sigue = crear("button", "Siguiente", "principal");
        sigue.addEventListener("click", () => { i++; ronda(); });
        zona.append(sigue);
      });
      fila.append(b);
    });
  };
  ronda();
}

const ocupado = si => $("analizar").disabled = $("reto").disabled = si;

$("formulario").addEventListener("submit", async e => {
  e.preventDefault();
  if ($("analizar").disabled) return;
  ocupado(true);
  $("resultados").hidden = true;
  try {
    pintar(await analizar($("dominio").value, t => $("estado").textContent = t));
    $("estado").textContent = "";
  } catch (error) { $("estado").textContent = error.message; }
  ocupado(false);
});
$("reto").addEventListener("click", () => {
  try { $("estado").textContent = ""; reto(); }
  catch (error) { $("estado").textContent = error.message; }
});
ocupado(false);
