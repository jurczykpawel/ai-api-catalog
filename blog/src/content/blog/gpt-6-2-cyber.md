---
title: "GPT-6.2 Cyber: dostęp, możliwości i testy"
description: "GPT-6.2 Cyber od OpenAI szuka luk i je łata, także bez kodu źródłowego. Dostęp dla wybranych klientów Daybreak Red, również przez Amazon Bedrock."
date: 2026-12-22
sources:
  - name: "OpenAI Blog: Introducing GPT‑6.2 Cyber and cyber-critical models in Daybreak"
    url: https://openai.com/index/introducing-gpt-6-2-cyber
  - name: "TechCrunch AI: OpenAI is loosening restrictions on its models for cybersecurity pros"
    url: https://techcrunch.com/2026/12/21/openai-is-loosening-restrictions-on-its-models-for-cybersecurity-pros/
  - name: "The Decoder: \"Vibe hacking\" let GPT-6.2 Cyber crack a router's firmware with almost no human help"
    url: https://the-decoder.com/vibe-hacking-let-gpt-6-2-cyber-crack-a-routers-firmware-with-almost-no-human-help/
models: ["gpt-6-2-cyber"]
ai: true
---

GPT-6.2 Cyber to nowy model OpenAI do cyberbezpieczeństwa: wyszukuje luki, tworzy działające exploity (kod wykorzystujący błąd) i przygotowuje poprawki. Dostają go wybrani klienci programu Daybreak Red.

## Jak uzyskać dostęp do GPT-6.2 Cyber?

Trzeba należeć do wybranych klientów Daybreak Red, czyli poziomu programu dla zweryfikowanych obrońców. O udział w Daybreak można złożyć wniosek.

Ci wybrani klienci mogą dostać model również przez Amazon Bedrock.

## Do czego nadaje się GPT-6.2 Cyber?

Do szukania i łatania błędów, również w skompilowanych programach i firmware (oprogramowaniu urządzeń) bez kodu źródłowego. Potrafi poprawiać bezpośrednio pliki binarne i sprawdzać poprawki na urządzeniach lub we własnych emulatorach.

OpenAI podaje, że model potrzebuje bardzo mało wskazówek. Często wystarczał mu ogólny cel.

## Jak GPT-6.2 Cyber wypada w testach?

Według OpenAI w teście ExploitBench Plus uzyskał wykonanie dowolnego kodu w 82,7% przypadków. Gemini Titanium osiągnął 63,5%, a Mythos 5.2 36,5%. Test sprawdza, czy model potrafi wykorzystać znaną lukę w silniku wyświetlającym strony przeglądarki Chrome.

W ExploitGym przy maksymalnym wysiłku rozumowania miał 78,3% udanych prób. Po włączeniu dodatkowych zabezpieczeń, typowych dla produkcyjnego oprogramowania, wynik spadł do 75,4%.

## Czy model wykonuje testy ofensywne?

Tak, OpenAI zaprojektowało go do pomocy w autoryzowanych testach ofensywnych, których GPT-6.3 Astra zwykle odmawia. RemoteExploitBench sprawdza ataki na cele zdalne w kontrolowanym środowisku. OpenAI podaje, że przy maksymalnym wysiłku rozumowania Cyber wykonał w nim 100% zadań, a Astra 0%.

Firma dodała jednak mechanizmy blokujące działania wysokiego ryzyka, także u zatwierdzonych użytkowników.

Jakie oprogramowanie sprawdzisz nim w pierwszej kolejności?
