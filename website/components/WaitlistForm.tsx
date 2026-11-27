"use client";

import { useState, type FormEvent } from "react";

const endpoint = process.env.NEXT_PUBLIC_WAITLIST_URL;

export function WaitlistForm() {
  const [email, setEmail] = useState("");
  const [note, setNote] = useState<{ text: string; error?: boolean } | null>(null);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const input = e.currentTarget.elements.namedItem("email") as HTMLInputElement;
    if (!input.checkValidity()) {
      setNote({ text: "Enter an email address like name@example.com.", error: true });
      input.focus();
      return;
    }
    if (!endpoint) {
      setNote({ text: "The waitlist opens soon. Nothing was sent yet, so check back in a few days." });
      return;
    }
    try {
      const res = await fetch(endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim() }),
      });
      if (!res.ok) throw new Error(String(res.status));
      setNote({ text: "You're on the list. We'll email you when maxio is ready." });
      setEmail("");
    } catch {
      setNote({ text: "Couldn't reach the waitlist. Check your connection and try again.", error: true });
    }
  }

  return (
    <>
      <form className="waitlist" noValidate onSubmit={onSubmit}>
        <label htmlFor="email" className="sr-only">
          Email address
        </label>
        <input
          id="email"
          name="email"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button className="btn" type="submit">
          Join the waitlist
        </button>
      </form>
      <p className={note?.error ? "form-note is-error" : "form-note"} role="status">
        {note?.text}
      </p>
    </>
  );
}
