import { SegmentedControl } from "@mantine/core";
import { LANGUAGES, type Language } from "../../i18n";
import { useLanguage, useMessages } from "../../state/languageStore";

/** Both languages stay visible, so nobody has to read the wrong one to find theirs. */
export function LanguageSwitch() {
  const { language, setLanguage } = useLanguage();
  const t = useMessages();
  return (
    <SegmentedControl
      size="xs"
      aria-label={t.language.label}
      value={language}
      onChange={(next) => setLanguage(next as Language)}
      data={LANGUAGES.map(({ value, short, name }) => ({
        value,
        label: (
          <span title={name} lang={value}>
            {short}
          </span>
        ),
      }))}
    />
  );
}
