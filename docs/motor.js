// Mismo algoritmo que shivatodomain/variants.py y risk.py. Las listas vienen de datos.json.
// tests/test_web.py comprueba que ambos generen lo mismo.

const ETIQUETA = /^(?!-)[a-z0-9-]{1,63}(?<!-)$/;

export function ascii(nombre) {
  // El navegador convierte a punycode (xn--).
  if (/[\s/?#@:\\%[\]]/.test(nombre)) return null;
  try { return new URL("http://" + nombre + "/").hostname; } catch { return null; }
}

export function separar(datos, entrada) {
  let t = String(entrada).trim().toLowerCase()
    .replace(/^[a-z][a-z0-9+.-]*:\/\//, "").split(/[/?#]/)[0].split("@").pop()
    .split(":")[0].replace(/^\.+|\.+$/g, "");
  t = ascii(t);
  const partes = (t || "").split(".");
  const compuestos = new Set(datos.compuestos);
  if (partes.length < 2 || !partes.every(p => ETIQUETA.test(p)) || compuestos.has(partes.join(".")))
    throw new Error("Escribe un dominio válido, por ejemplo mibanco.com.do");
  const n = partes.length > 2 && compuestos.has(partes.slice(-2).join(".")) ? 2 : 1;
  return [partes[partes.length - n - 1], partes.slice(-n).join(".")];
}

function* sustituciones(nombre, origen, destino) {
  for (let i = nombre.indexOf(origen); i !== -1; i = nombre.indexOf(origen, i + 1))
    yield nombre.slice(0, i) + destino + nombre.slice(i + origen.length);
}

function* nombres(d, nombre) {
  const validos = d.letras + d.digitos + "-";
  for (let i = 0; i < nombre.length; i++) {
    const c = nombre[i], a = nombre.slice(0, i), z = nombre.slice(i + 1);
    yield ["omision", a + z];
    yield ["repeticion", a + c + c + z];
    for (const k of d.teclado[c] || "") {
      yield ["reemplazo", a + k + z];
      yield ["insercion", a + k + c + z];
      yield ["insercion", a + c + k + z];
    }
    for (let bit = 0; bit < 8; bit++) {
      const otro = String.fromCharCode(c.charCodeAt(0) ^ (1 << bit));
      if (validos.includes(otro)) yield ["bitsquatting", a + otro + z];
    }
    if ("aeiou".includes(c)) for (const v of "aeiou") yield ["vocal", a + v + z];
    for (const u of d.unicode[c] || "") yield ["homoglifo-unicode", a + u + z];
  }
  for (let i = 0; i < nombre.length - 1; i++)
    yield ["transposicion", nombre.slice(0, i) + nombre[i + 1] + nombre[i] + nombre.slice(i + 2)];
  for (let i = 1; i < nombre.length; i++) {
    yield ["guion", nombre.slice(0, i) + "-" + nombre.slice(i)];
    yield ["punto", nombre.slice(0, i) + "." + nombre.slice(i)];
  }
  for (const [origen, destinos] of Object.entries(d.ascii))
    for (const destino of destinos)
      for (const n of sustituciones(nombre, origen, destino)) yield ["homoglifo", n];
  for (const [origen, destino] of d.fonetica)
    for (const n of sustituciones(nombre, origen, destino)) yield ["fonetica", n];
  yield ["fonetica", "h" + nombre];
  for (const c of d.letras + d.digitos) yield ["adicion", nombre + c];
  yield ["plural", nombre + "es"];
  for (const p of d.palabras)
    for (const n of [nombre + p, nombre + "-" + p, p + nombre, p + "-" + nombre])
      yield ["palabra", n];
  yield ["sin-punto", "www" + nombre];
  yield ["sin-punto", "www-" + nombre];
}

export function generar(d, entrada, tecnicas = d.tecnicas) {
  const [nombre, sufijo] = separar(d, entrada);
  const elegidas = new Set(tecnicas);
  const candidatos = d.tlds.map(t => ["tld", nombre, t]);
  candidatos.push(["sin-punto", nombre + sufijo.replaceAll(".", ""), "com"]);
  for (const [tecnica, nuevo] of nombres(d, nombre)) candidatos.push([tecnica, nuevo, sufijo]);
  const orden = t => d.tecnicas.indexOf(t);
  candidatos.sort((x, y) => orden(x[0]) - orden(y[0]));

  const vistos = new Set([nombre + "." + sufijo]);
  const resultado = [];
  for (const [tecnica, nuevo, fin] of candidatos) {
    if (!elegidas.has(tecnica) || !nuevo) continue;
    const unicode = nuevo + "." + fin;
    const a = ascii(unicode);
    if (!a || vistos.has(a) || a.length > 253) continue;
    const partes = a.split(".");
    if (!partes.every(p => ETIQUETA.test(p))) continue;
    if (partes.some(p => p.slice(2, 4) === "--" && !p.startsWith("xn--"))) continue;
    vistos.add(a);
    resultado.push({dominio: a, unicode, tecnica});
  }
  return resultado;
}

export function evaluar(d, r, original, hoy = new Date()) {
  let puntos = 0;
  const motivos = [];
  const sumar = (v, m) => { puntos += v; motivos.push(m); };
  if (r.mx.length) sumar(20, "puede enviar o recibir correo (MX)");
  if (r.a.length) sumar(15, "tiene un servidor activo");
  if (r.tecnica in d.pesos) sumar(d.pesos[r.tecnica], "imitación por " + r.tecnica);
  if (r.creado) {
    const dias = Math.floor((hoy - new Date(r.creado + "T00:00:00Z")) / 86400000);
    if (dias <= 30) sumar(30, `registrado hace ${Math.max(dias, 0)} días`);
    else if (dias <= 180) sumar(15, `registrado hace ${dias} días`);
  }
  if (r.ns.length && r.ns.join() === original.ns.join()) {
    puntos = Math.min(puntos, 20);
    motivos.unshift("posiblemente tuyo (mismos servidores DNS): confírmalo");
  }
  puntos = Math.max(0, Math.min(100, puntos));
  const nivel = puntos >= 60 ? "alto" : puntos >= 30 ? "medio" : "bajo";
  const descaro = puntos >= 80 ? "Descarado nivel Dios" : puntos >= 60 ? "Tremendo descaro"
    : puntos >= 30 ? "Sospechosito" : "Tranqui… por ahora";
  return {riesgo: puntos, nivel, descaro, motivos};
}
