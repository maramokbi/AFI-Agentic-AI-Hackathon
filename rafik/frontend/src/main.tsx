import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes } from "react-router-dom";
import "./styles.css";
import { AdminApp } from "./admin/AdminApp";
import { Cadre } from "./composants/Cadre";
import { Fournisseur, useApp } from "./contexte";
import { Echeances } from "./pages/Echeances";
import { Journal } from "./pages/Journal";
import { Marche } from "./pages/Marche";
import { Marches } from "./pages/Marches";
import { Plan } from "./pages/Plan";
import { TableauAFI } from "./pages/TableauAFI";
import { Regles } from "./pages/Regles";
import { Accueil } from "./pages/Accueil";
import { Aide } from "./pages/Aide";
import { Analyses } from "./pages/Analyses";
import { Connexion } from "./pages/Connexion";
import { Textes } from "./pages/Textes";

/** Plateforme des employés : écran de connexion tant qu'aucune session validée n'est ouverte. */
function Protege() {
  const { session } = useApp();
  return session ? <Cadre /> : <Connexion />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Fournisseur>
      <BrowserRouter>
        <Routes>
          <Route path="admin/*" element={<AdminApp />} />
          <Route element={<Protege />}>
            <Route index element={<Accueil />} />
            <Route path="analyses" element={<Analyses />} />
            <Route path="aide" element={<Aide />} />
            <Route path="tableau-afi" element={<TableauAFI />} />
            <Route path="plan" element={<Plan />} />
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
