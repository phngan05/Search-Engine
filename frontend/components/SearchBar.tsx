"use client";

import { SubmitEvent, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import Icon from "./Icon";

const topics = ["neural retrieval", "language models", "quantum", "machine learning"];

export default function SearchBar({ query, onSearch }: { query: string; onSearch: (value: string) => void }) {
  const [draft, setDraft] = useState(query);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const input = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const timer = setTimeout(() => { setDraft(query); setOpen(false); }, 0);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = setTimeout(async () => {
      if (draft.trim().length < 2) { setSuggestions([]); return; }
      try {
        const response = await api<{ items: string[] }>(`suggestions?q=${encodeURIComponent(draft)}&limit=5`, controller.signal);
        if (!controller.signal.aborted) { setSuggestions(response.items); setActive(-1); }
      } catch { if (!controller.signal.aborted) setSuggestions([]); }
    }, 250);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [draft]);

  function submit(value: string) {
    setDraft(value);
    setOpen(false);
    onSearch(value.trim());
  }

  function onSubmit(event: SubmitEvent) {
    event.preventDefault();
    submit(open && active >= 0 && active < suggestions.length ? suggestions[active] : draft);
  }

  return <section className="search-section" aria-label="Tìm kiếm bài báo">
    <form className="search-form" onSubmit={onSubmit}>
      <Icon name="search" size={23}/>
      <div className="input-wrap">
        <label className="sr-only" htmlFor="paper-query">Từ khóa, tiêu đề hoặc tác giả</label>
        <input id="paper-query" ref={input} value={draft} placeholder="Tìm một ý tưởng, chủ đề hoặc tác giả…" autoComplete="off"
          role="combobox" aria-expanded={open && suggestions.length > 0} aria-controls="search-suggestions" aria-autocomplete="list"
          aria-activedescendant={open && active >= 0 ? `suggestion-${active}` : undefined}
          onChange={e => { setDraft(e.target.value); setSuggestions([]); setOpen(true); setActive(-1); }}
          onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 150)}
          onKeyDown={e => {
            if (e.key === "Escape") { setOpen(false); setActive(-1); }
            if ((e.key === "ArrowDown" || e.key === "ArrowUp") && suggestions.length) {
              e.preventDefault(); setOpen(true);
              setActive(i => e.key === "ArrowDown" ? (i + 1) % suggestions.length : i <= 0 ? suggestions.length - 1 : i - 1);
            }
          }}/>
        {open && suggestions.length > 0 && <ul id="search-suggestions" className="suggestions" role="listbox">
          {suggestions.map((suggestion, i) => <li key={suggestion} role="option" aria-selected={active === i} id={`suggestion-${i}`}>
            <button type="button" tabIndex={-1} onMouseDown={e => e.preventDefault()} onClick={() => submit(suggestion)}>
              <Icon name="search" size={16}/>{suggestion}<Icon name="arrow" size={15}/>
            </button>
          </li>)}
        </ul>}
      </div>
      {draft && <button type="button" className="icon-button clear-query" aria-label="Xóa từ khóa" onClick={() => { setDraft(""); input.current?.focus(); }}><Icon name="close" size={17}/></button>}
      <button className="primary-button" type="submit">Tìm kiếm <Icon name="arrow" size={18}/></button>
    </form>
    <div className="topic-row"><span>Thử khám phá</span>{topics.map(topic => <button key={topic} onClick={() => submit(topic)}>{topic}<Icon name="arrow" size={12}/></button>)}</div>
  </section>;
}
