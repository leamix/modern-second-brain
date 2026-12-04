import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import "./styles/tokens.css";
import "./styles/app.css";
import "./styles/glisse.css";
import "./styles/setup.css";

createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
