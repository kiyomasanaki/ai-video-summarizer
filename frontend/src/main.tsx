import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles/theme.css";
import "./styles/layout.css";
import "./styles/components.css";
import "./styles/result.css";
import "./styles/misc.css";

const container = document.getElementById("root");
if (!container) throw new Error("Élément #root introuvable.");

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
