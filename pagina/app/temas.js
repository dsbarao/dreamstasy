"use strict";
/* Os temas. O escolhido fica guardado no aparelho e vale antes de a pagina aparecer. */
const $ = (s, e = document) => e.querySelector(s);
const ponte = window.Aparelho || null;   // ligacao com o app Android; vazia no navegador
const TEMAS = {
  cinema:     ["Cinema", "radial-gradient(circle at 50% 30%,#f7e9d2 0 14%,#0000 15%),repeating-linear-gradient(90deg,#4c0e25 0 8px,#8f2347 8px 14px,#2b0714 14px 20px)"],
  original:   ["Original", "linear-gradient(140deg,#5b3fc4,#2479b8)"],
  deserto:    ["Sol do Deserto", "radial-gradient(circle at 50% 78%,#fff27a 0 16%,#0000 17%),linear-gradient(#1c3f9b,#e2662b 72%,#8c3340 73%)"],
  vento:      ["Vale do Vento", "radial-gradient(circle at 70% 40%,#ff9a4a 0 18%,#0000 19%),linear-gradient(#2f7a58,#f6bd55 72%,#1e4a3a 73%)"],
  nanquim:    ["Lua de Nanquim", "radial-gradient(circle at 50% 45%,#fff 0 26%,#0000 27%),linear-gradient(#aab3bf,#0b0b0e 80%)"],
  crepusculo: ["Jardim do Crepúsculo", "radial-gradient(circle at 40% 46%,#ffe9c4 0 20%,#0000 21%),linear-gradient(#5b2a80,#e0679a 74%,#341a4e 75%)"],
  selva:      ["Selva Esmeralda", "radial-gradient(circle at 62% 42%,#fff8cf 0 14%,#0000 15%),linear-gradient(#0e6f86,#f4e9a4 70%,#1f6e58 71%)"],
};
let tema = "cinema";
try { tema = (ponte ? ponte.tema() : localStorage.getItem("tema")) || tema; } catch {}
if (!Object.hasOwn(TEMAS, tema)) tema = "cinema";
function marca() { const r = document.documentElement; r.dataset.tema = tema; r.classList.toggle("cenario", tema !== "cinema" && tema !== "original"); }
marca();
