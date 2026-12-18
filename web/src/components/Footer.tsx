import Link from "next/link";

const FOOTER_LINKS = [
  { href: "/sources/", label: "Sources we cover" },
  { href: "/about/", label: "About" },
  { href: "/disclaimer/", label: "Disclaimer" },
  { href: "/privacy/", label: "Privacy" },
  { href: "/contact/", label: "Contact / Report error" },
  { href: "/rss.xml", label: "RSS" },
];

export function Footer({ hasSampleData }: { hasSampleData: boolean }) {
  return (
    <footer className="bg-[var(--color-navy)] text-[var(--color-footer-text)] mt-[64px] py-[32px]">
      <div className="jobsetu-container flex flex-col gap-4 min-[760px]:flex-row min-[760px]:items-center min-[760px]:justify-between">
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
          <span className="text-white font-bold text-[16px]">JobSetu</span>
          <nav aria-label="Footer navigation" className="flex flex-wrap items-center gap-x-4 gap-y-2">
            {FOOTER_LINKS.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="text-[14px] text-[var(--color-footer-text)] hover:text-white underline-offset-4 hover:underline no-underline min-h-[36px] inline-flex items-center"
              >
                {link.label}
              </Link>
            ))}
          </nav>
        </div>
        <p className="text-[13px] text-[var(--color-footer-text)] m-0">
          {hasSampleData ? "Preview with clearly labelled sample data. " : ""}
          Not an official government website.
        </p>
      </div>
    </footer>
  );
}
