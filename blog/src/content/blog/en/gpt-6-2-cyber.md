---
title: "GPT-6.2 Cyber: access, features and benchmarks"
description: "GPT-6.2 Cyber from OpenAI finds and patches flaws, even without source code. Access: select Daybreak Red customers, including via Amazon Bedrock."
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

GPT-6.2 Cyber is OpenAI's new cybersecurity model: it finds vulnerabilities, builds working exploits and writes fixes. It is available to select customers of the Daybreak Red program.

## How do you get access to GPT-6.2 Cyber?

You need to be one of the select customers in Daybreak Red, the program's tier for vetted defenders. You can apply to join Daybreak.

Those select customers can also get the model through Amazon Bedrock.

## What is GPT-6.2 Cyber good at?

It finds and patches bugs, including in compiled software and device firmware without source code. It can patch binary files directly and test its fixes on physical devices or in emulators it builds itself.

OpenAI says the model needs very little human guidance. A high-level goal was often enough.

## How does GPT-6.2 Cyber score on benchmarks?

OpenAI reports that it achieved arbitrary code execution in 82.7% of cases on ExploitBench Plus. Gemini Titanium reached 63.5% and Mythos 5.2 36.5%. The test checks whether a model can exploit a known flaw in Chrome's page rendering engine.

On ExploitGym at maximum reasoning effort, it succeeded in 78.3% of attempts. With extra protections common in production software switched on, the rate was 75.4%.

## Will it do offensive security testing?

Yes, OpenAI designed it to help with authorized offensive testing that GPT-6.3 Astra would ordinarily refuse. RemoteExploitBench tests attacks on remote targets in a controlled environment. OpenAI says that at maximum reasoning effort, Cyber completed 100% of its tasks and Astra 0%.

The company has also added controls that block high-risk activity, even for approved users.

Which software would you check with it first?
