import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./styles.css";
import { Cadre } from "./composants/Cadre";
import { Fournisseur } from "./contexte";
import { Echeances } from "./pages/Echeances";
import { Journal } from "./pages/Journal";
import { Marche } from "./pages/Marche";
import { Marches } from "./pages/Marches";
import { Regles } from "./pages/Regles";
import { TableauDeBord } from "./pages/TableauDeBord";
import { Textes } from "./pages/Textes";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Fournisseur>
      <BrowserRouter>
        <Routes>
          <Route element={<Cadre />}>
            <Route index element={<TableauDeBord />} />
            <Route path="marches" element={<Marches />} />
            <Route path="marches/:ref" element={<Marche />} />
            <Route path="echeances" element={<Echeances />} />
            <Route path="textes" element={<Textes />} />
            <Route path="regles" element={<Regles />} />
            <Route path="journal" element={<Journal />} />
            <Route path="*" element={<p className="text-ink-2">Page introuvable. Revenez au tableau de bord.</p>} />
          </Route>
        </Routes>
      </BrowserRouter>
    </Fournisseur>
  </StrictMode>,
);
