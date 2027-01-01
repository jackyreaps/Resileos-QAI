"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { GoldenSpiral } from "@/components/visual/GoldenSpiral";
import { csrfHeaders, loadSession } from "@/lib/session";

type FileRow = { id: string; name: string; kind?: string; size?: number; created_at?: string };

export default function FilesPage() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);
  const [files, setFiles] = useState<FileRow[]>([]);
  const [used, setUsed] = useState("");
  const [message, setMessage] = useState("");

  async function load() {
    const res = await fetch("/api/session/v1/files", { credentials: "same-origin" });
    const data = (await res.json().catch(() => ({}))) as { files?: FileRow[]; used?: number; limits?: { max_total?: number }; detail?: string };
    if (!res.ok) {
      setMessage(data.detail || "Could not load your files.");
      return;
    }
    setFiles(data.files || []);
    const total = data.limits?.max_total || 104857600;
    setUsed(`${Math.round((data.used || 0) / 1024)} KB of ${Math.round(total / 1048576)} MB used`);
  }

  useEffect(() => {
    loadSession()
      .then((session) => {
        setSignedIn(Boolean(session.signed_in));
        if (session.signed_in) return load();
        return undefined;
      })
      .catch(() => setMessage("Could not read the session."));
  }, []);

  async function upload(list: FileList | null) {
    if (!list?.length) return;
    for (const file of Array.from(list)) {
      setMessage(`Uploading ${file.name}…`);
      const form = new FormData();
      form.append("file", file, file.name);
      const res = await fetch("/api/session/v1/files", {
        method: "POST",
        credentials: "same-origin",
        headers: await csrfHeaders({}, "POST"),
        body: form,
      });
      const data = (await res.json().catch(() => ({}))) as { detail?: string };
      if (!res.ok) {
        setMessage(data.detail || `Could not upload ${file.name}.`);
        return;
      }
    }
    setMessage("Uploaded.");
    await load();
  }

  async function remove(file: FileRow) {
    if (!window.confirm(`Delete ${file.name}?`)) return;
    const res = await fetch(`/api/session/v1/files/${encodeURIComponent(file.id)}`, {
      method: "DELETE",
      credentials: "same-origin",
      headers: await csrfHeaders({}, "DELETE"),
    });
    if (!res.ok) {
      setMessage("Could not delete that file.");
      return;
    }
    await load();
  }

  if (signedIn === false) {
    return (
      <main className="mx-auto flex w-full max-w-lg flex-col gap-4 px-4 py-10">
        <h1 className="text-3xl font-semibold">My files</h1>
        <p className="text-muted-foreground">Sign in to see files that belong to your account.</p>
        <Button asChild>
          <Link href="/login?next=/files">Sign in</Link>
        </Button>
      </main>
    );
  }

  return (
    <main className="mx-auto flex w-full max-w-3xl flex-col gap-6 px-4 py-10">
      <header>
        <div className="flex items-center gap-3">
          <GoldenSpiral className="h-12 w-12" />
          <h1 className="font-display text-3xl font-semibold">My files</h1>
        </div>
        <p className="mt-2 text-muted-foreground">
          Pictures, short videos, PDFs, and notes you uploaded. Only you can see them. Reuse one in Chat or Studio, download it, or delete it.
        </p>
      </header>
      <div className="flex flex-wrap items-center gap-3">
        <label className="inline-flex h-10 cursor-pointer items-center rounded-full bg-primary px-4 text-sm text-primary-foreground">
          Upload a file
          <input className="sr-only" type="file" multiple onChange={(event) => upload(event.target.files)} />
        </label>
        <span className="text-xs text-muted-foreground">{used}</span>
      </div>
      {message ? <p className="text-sm text-muted-foreground">{message}</p> : null}
      <ul className="grid gap-3">
        {files.map((file) => (
          <li key={file.id} className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-border bg-card p-4">
            <div>
              <div className="font-medium">{file.name}</div>
              <div className="text-xs text-muted-foreground">{file.kind || "file"}</div>
            </div>
            <div className="flex flex-wrap gap-2 text-sm">
              <Link className="text-primary underline" href={`/chat?file=${encodeURIComponent(file.id)}&name=${encodeURIComponent(file.name)}`}>
                Use in Chat
              </Link>
              <a className="text-primary underline" href={`/api/session/v1/files/${encodeURIComponent(file.id)}`} download={file.name}>
                Download
              </a>
              <button type="button" className="text-red-600 underline" onClick={() => remove(file)}>
                Delete
              </button>
            </div>
          </li>
        ))}
      </ul>
      {!files.length ? <p className="text-sm text-muted-foreground">No files yet. Upload one here, or attach something in Chat.</p> : null}
    </main>
  );
}
