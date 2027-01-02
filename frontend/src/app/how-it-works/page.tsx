import Link from "next/link";

import { Button } from "@/components/ui/button";
import { capabilitiesByGroup } from "@/lib/capabilities";

export default function HowItWorksPage() {
  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-8 px-4 py-10">
      <header className="space-y-3">
        <p className="text-sm font-medium text-primary">How it works</p>
        <h1 className="text-3xl font-semibold tracking-tight">Souls learn. Worlds open. Checks stay nearby.</h1>
        <p className="text-muted-foreground">
          Resileos is a workspace of characters, rooms, and tools. A Soul can talk, remember, and practice. Studio and
          Play let you make and walk small worlds. Agents can take steps, and risky ones wait for you. Saved facts and
          receipts help you trust the result. They are not the headline.
        </p>
      </header>

      <section className="grid gap-4">
        <article className="rounded-2xl border border-border bg-card p-5">
          <h2 className="text-lg font-medium">A stored fact</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            After a fact is saved, asking for it returns that fact. Chat is the everyday way to try this. A Soul can keep
            the same fact in its own memory after you save it.
          </p>
        </article>
        <article className="rounded-2xl border border-border bg-card p-5">
          <h2 className="text-lg font-medium">An unknown</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            Unknown pairs stay empty. The engine abstains instead of guessing. If Chat then searches the web, it shows the
            pages and waits for you to save anything.
          </p>
        </article>
        <article className="rounded-2xl border border-border bg-card p-5">
          <h2 className="text-lg font-medium">Facts that disagree</h2>
          <p className="mt-2 text-sm text-muted-foreground">
            When two dated facts overlap and disagree, the answer is a conflict instead of a silent pick. You can open the
            receipt and see both sides.
          </p>
        </article>
      </section>

      {capabilitiesByGroup().map(({ group, items }) => (
        <section key={group} className="space-y-3">
          <h2 className="text-xl font-semibold">{group}</h2>
          {items.map((item) => (
            <article key={item.id} className="rounded-2xl border border-border bg-card p-5">
              <h3 className="text-lg font-medium">{item.title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{item.blurb}</p>
              <Link href={item.href} className="mt-2 inline-block text-sm text-primary underline">
                {item.status === "soon" ? "Coming soon" : "Open"}
              </Link>
            </article>
          ))}
        </section>
      ))}

      <section id="titanos" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">The memory engine</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          Ask, list, and follow a chain. Answers come back as accepted, unknown, or conflict. The helper map lives on the Helpers page.
        </p>
      </section>
      <section id="capable" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">What you can already do</h2>
        <p className="mt-2 text-sm text-muted-foreground">Talk, train, make, and check. Each card above opens the matching room.</p>
      </section>
      <section id="time" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Dated facts</h2>
        <p className="mt-2 text-sm text-muted-foreground">A fact can have a start and end. Overlapping disagreements stay a conflict.</p>
      </section>
      <section id="senses" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Reading a page</h2>
        <p className="mt-2 text-sm text-muted-foreground">Chat can check a public URL without saving it.</p>
      </section>
      <section id="experimental" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Still in research</h2>
        <p className="mt-2 text-sm text-muted-foreground">Making new pictures or clips from a prompt is not shipped. Studio can work with files you already have.</p>
      </section>
      <section id="bench" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Measured benches</h2>
        <p className="mt-2 text-sm text-muted-foreground">Older bench notes stay in the repo artifacts. They are a hardware floor, not a hosted quote.</p>
      </section>
      <section id="rslz" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Portable memory files</h2>
        <p className="mt-2 text-sm text-muted-foreground">Chat can download a demo .rslz snapshot. Sign in to restore your own memory.</p>
      </section>
      <section id="security" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Safety</h2>
        <p className="mt-2 text-sm text-muted-foreground">Secrets stay in the vault. Risky agent writes wait for your approval.</p>
      </section>
      <section id="economics" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Cost notes</h2>
        <p className="mt-2 text-sm text-muted-foreground">Plans and step costs are on Pricing. A measured bench is not a change to those prices.</p>
      </section>
      <section id="roadmap" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Coming later</h2>
        <p className="mt-2 text-sm text-muted-foreground">Native Clay builds and full clip generation are still landing. Commons posting, remixes, and consensus are already on this site.</p>
      </section>
      <section id="quickstart" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Quick start</h2>
        <p className="mt-2 text-sm text-muted-foreground">Open Chat, try a sample question, or talk to a Soul. Sign in when you want to keep the work.</p>
      </section>
      <section id="faq" className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">Questions</h2>
        <p className="mt-2 text-sm text-muted-foreground">
          Signed-out use has a daily visit limit. The default is 200 visits per network per day. Sign in to save conversations.
        </p>
      </section>

      <section className="rounded-2xl border border-border bg-card p-5">
        <h2 className="text-lg font-medium">What this site is not</h2>
        <ul className="mt-3 list-disc space-y-2 pl-5 text-sm text-muted-foreground">
          <li>Not a next-word guesser. Answers come from stored facts, or the system says it does not know.</li>
          <li>Not a claim that every picture on the marketing site was generated by the engine.</li>
          <li>Commons posting and remixes are live. They share a short change, not a private file.</li>
          <li>Native Clay builds and full clip generation are not running in this preview.</li>
        </ul>
      </section>

      <div className="flex flex-wrap gap-3">
        <Button asChild>
          <Link href="/souls">Talk to a Soul</Link>
        </Button>
        <Button asChild variant="outline">
          <Link href="/everything">Everything it can do</Link>
        </Button>
      </div>
    </main>
  );
}
