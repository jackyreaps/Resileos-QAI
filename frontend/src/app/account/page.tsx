"use client";

import { useEffect, useState } from "react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { csrfHeaders, loadSession, rememberCsrf } from "@/lib/session";

export default function AccountPage() {
  const [email, setEmail] = useState("");
  const [signedIn, setSignedIn] = useState(false);
  const [message, setMessage] = useState("Checking your session…");

  useEffect(() => {
    loadSession()
      .then((body) => {
        setSignedIn(Boolean(body.signed_in));
        setEmail(body.email || "");
        setMessage(body.signed_in ? "" : "You are signed out.");
      })
      .catch(() => setMessage("Could not read the session."));
  }, []);

  async function logout() {
    const res = await fetch("/api/session/logout", {
      method: "POST",
      credentials: "same-origin",
      headers: await csrfHeaders({}, "POST"),
    });
    if (!res.ok) {
      setMessage("Could not sign out.");
      return;
    }
    rememberCsrf("");
    setSignedIn(false);
    setEmail("");
    setMessage("You are signed out.");
  }

  return (
    <main className="mx-auto flex w-full max-w-md flex-col gap-6 px-4 py-10">
      <header>
        <h1 className="text-3xl font-semibold">Account</h1>
        <p className="mt-2 text-sm text-muted-foreground">{signedIn ? email : message}</p>
      </header>
      {signedIn ? (
        <Button type="button" variant="outline" onClick={logout}>
          Sign out
        </Button>
      ) : (
        <Button asChild>
          <Link href="/login?next=/account">Sign in</Link>
        </Button>
      )}
    </main>
  );
}
