import { NumberTicker } from "@/components/ui/number-ticker";

const CREDITS = [
  { file: "zeus.webp", figure: "Zeus Ammon", reference: "The Met, object 257864, CC0" },
  { file: "apollo.webp", figure: "Apollo", reference: "The Met, object 255057, CC0" },
  { file: "hades.webp", figure: "Hades, Serapis type", reference: "Vatican Museums, inv. 689, public domain" },
  { file: "iris.webp", figure: "Iris, Parthenon", reference: "British Museum, public domain" },
  { file: "hermes.webp", figure: "Hermes", reference: "The Met, object 254925, CC0" },
  { file: "athena.webp", figure: "Athena", reference: "The Met, object 251476, CC0" },
  { file: "themis.webp", figure: "Themis", reference: "National Archaeological Museum, Athens, NAMA 231, CC0" },
  { file: "nike.webp", figure: "Nike", reference: "The Met, object 247495, CC0" },
  { file: "atlas.webp", figure: "Farnese Atlas", reference: "Museo Archeologico Nazionale di Napoli, CC0" },
  { file: "metis.webp", figure: "Metis", reference: "No sculpture reference" },
  { file: "momus.webp", figure: "Momus", reference: "No sculpture reference" },
  { file: "hephaestus.webp", figure: "Hephaestus", reference: "No sculpture reference" },
  { file: "titanos.webp", figure: "Titanos", reference: "No single sculpture. Series-matched figurehead." },
  { file: "aphrodite.webp", figure: "Aphrodite", reference: "Invented for this site" },
  { file: "psyche.webp", figure: "Psyche", reference: "Invented for this site" },
  { file: "eat.webp", figure: "Eat", reference: "Invented for this site. Not Cerberus." },
  { file: "clotho.webp", figure: "Clotho", reference: "Invented for this site" },
  { file: "lachesis.webp", figure: "Lachesis", reference: "Invented for this site" },
  { file: "atropos.webp", figure: "Atropos", reference: "Invented for this site" },
  { file: "harmonia.webp", figure: "Harmonia", reference: "Invented for this site" },
  { file: "calliope.webp", figure: "Calliope", reference: "Invented for this site" },
  { file: "ligeia.webp", figure: "Ligeia", reference: "Invented for this site" },
  { file: "echo.webp", figure: "Echo", reference: "Invented for this site" },
];

export default function CreditsPage() {
  return (
    <main className="mx-auto flex w-full max-w-4xl flex-col gap-8 px-4 py-10">
      <header className="space-y-3">
        <p className="text-sm font-medium text-primary">Credits</p>
        <h1 className="text-3xl font-semibold">Site art, named honestly.</h1>
        <p className="text-sm text-muted-foreground">
          <NumberTicker value={CREDITS.length} /> credited portraits
        </p>
        <p className="text-muted-foreground">
          Every portrait on this site is an AI-generated composition. Where a public-domain museum photograph was the identity
          reference, that photograph is credited below. The portrait on the page is not the photograph. Light sweeps are site
          craft, not pictures the engine generated.
        </p>
      </header>
      <div className="overflow-x-auto rounded-2xl border border-border">
        <table className="w-full text-left text-sm">
          <thead className="bg-muted">
            <tr>
              <th className="px-3 py-2">File</th>
              <th className="px-3 py-2">Figure</th>
              <th className="px-3 py-2">Reference</th>
            </tr>
          </thead>
          <tbody>
            {CREDITS.map((row) => (
              <tr key={row.file} className="border-t border-border">
                <td className="px-3 py-2 font-mono text-xs">{row.file}</td>
                <td className="px-3 py-2">{row.figure}</td>
                <td className="px-3 py-2 text-muted-foreground">{row.reference}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}
