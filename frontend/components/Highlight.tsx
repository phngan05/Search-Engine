function decode(text: string) {
  return text.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#(?:x27|39);/g, "'").replace(/&amp;/g, "&");
}
// All content is React text. Only exact <em> segments become <mark>; no raw HTML.
export default function Highlight({ text }: { text: string }) {
  return <>{text.split(/(<em>[\s\S]*?<\/em>)/g).map((part, i) => part.startsWith("<em>") && part.endsWith("</em>") ? <mark key={i}>{decode(part.slice(4, -5))}</mark> : decode(part))}</>;
}
