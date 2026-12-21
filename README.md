Hello! My name is **Luke Hollenback** 👋. You can see some of what I have worked on below, or you can check out my [portfolio](https://lukehollenback.me).

<!-- lately:start -->
## 🛠️ Lately

_The week ending December 21, 2026._

- **[image-proxy](https://github.com/lukehollenback/image-proxy)**: I built an image proxy in Rust that runs on Cloudflare Workers and rounds corners, resizes, and converts images chosen in the URL, so READMEs can show rounded screenshots. It decodes large JPEGs and PNGs at reduced size, keeps each request within a memory budget, and is fuzzed in CI.
- **[satchel](https://github.com/lukehollenback/satchel)**: I took my self-hosted game asset library from a command-line importer to a full web UI. People can now browse packs and their assets, confirm licenses, set policies for the license terms a project needs, note purchases, and export the catalog for backup. MCP access for agents is up next.
- **[icloud-remote-mcp](https://github.com/lukehollenback/icloud-remote-mcp)**: I released a container you host yourself that gives Claude access to iCloud Calendar, Mail, and Contacts.
- **[claude-plugins](https://github.com/lukehollenback/claude-plugins)**: I started a marketplace of Claude and Claude Code plugins for spec-driven development, coding standards, and writing, meant to replace my claude-template.
<!-- lately:end -->

<!-- featured:start -->
## ⭐ Featured Project

**[Vocablo](https://getvocablo.com)** teaches real, conversational Mexican Spanish through widgets on your iPhone, iPad, and Mac, so you pick up words just by glancing at your screen. It also has practice games and conversations with an on-device model, with no account needed.

<p align="center"><a href="https://getvocablo.com"><img src="https://image-proxy.lukehollenback.me/r=20,w=600,dpr=2,f=webp/https://raw.githubusercontent.com/lukehollenback/vocablo-website/main/assets/og-image.jpg" alt="Three Vocablo screens on iPhone: learned words and progress, a vocabulary widget, and a Spanish conversation with an on-device model." width="600"></a></p>
<!-- featured:end -->

<!-- writing:start -->
## ✍️ Latest Writing

- **[The AI Stack Trifecta](https://lukehollenback.me/writing/the-ai-stack-trifecta)** (October 8, 2026): Automation, data, and application layers, and why AI agents need all three to work.
- **[Engineers Are Optimizing for the Wrong Kind of Correct](https://lukehollenback.me/writing/engineers-are-optimizing-for-the-wrong-kind-of-correct)** (September 18, 2026): AI isn’t producing slop. Your missing quality gates are.
- **[We Looked at Claude Code's Architecture. It Looked Familiar.](https://lukehollenback.me/writing/we-looked-at-claude-codes-architecture)** (April 2, 2026): What Anthropic's leaked source confirms about building agentic systems for the enterprise.
<!-- writing:end -->

<!-- repo-index:start -->
## 📦 Repositories

### 🔌 MCP Servers & Agent Services

_Servers and services that give AI agents new data, tools, or context._

- 🟢 **[icloud-remote-mcp](https://github.com/lukehollenback/icloud-remote-mcp)**: Gives Claude and other MCP clients access to iCloud Calendar, Mail, and Contacts from a container on your own server.
- 🟢 **[obsidian-headless-mcp](https://github.com/lukehollenback/obsidian-headless-mcp)**: Gives Claude and other MCP clients access to an Obsidian vault from your own server, with no desktop app running.

### 🤖 AI-Assisted Development

_Templates, standards, and tooling for building software with AI in the loop._

- 🟢 **[claude-plugins](https://github.com/lukehollenback/claude-plugins)**: A marketplace of Claude and Claude Code plugins for spec-driven development, coding standards, and writing, and the successor to claude-template.
- 🗄️ **[claude-template](https://github.com/lukehollenback/claude-template)**: Sets up Claude Code projects for spec-driven development, and has been superseded by [claude-plugins](https://github.com/lukehollenback/claude-plugins).
- 🗄️ **[coding-standards](https://github.com/lukehollenback/coding-standards)**: Personal coding standards, templates, and kickoff prompts for AI-assisted projects, also superseded by claude-plugins.
- 🗄️ **[ai-codereviewer](https://github.com/lukehollenback/ai-codereviewer)** (fork): A GitHub Action that reviews pull requests with OpenAI models, extended with custom prompting and newer model support.

### 📱 Apps

_Software for people to use, along with the sites that support it._

- 🟢 **[vocablo-website](https://github.com/lukehollenback/vocablo-website)**: The site for [Vocablo](https://getvocablo.com), which teaches Mexican Spanish through iPhone, iPad, and Mac widgets. Get it on the [App Store](https://apps.apple.com/app/vocablo-learn-mexican-spanish/id6790215871).
- 🟢 **[satchel](https://github.com/lukehollenback/satchel)**: A self-hosted game asset library, in early development. People can browse packs, licenses, and project policies in its web UI today, and MCP access for agents comes next.
- 🟢 **[wallpaper-generator](https://github.com/lukehollenback/wallpaper-generator)**: Makes desktop and mobile wallpapers from color-theory palettes and layered patterns. [Try it in your browser](https://lukehollenback.me/wallpaper-generator/).

### 🎮 Games

_Playable games, finished or not, along with their servers._

- 🗄️ **[cryptic](https://github.com/lukehollenback/cryptic)**: A short, eerie Halloween mystery made in Godot. [Play it on itch.io](https://lukehollenback.itch.io/cryptic).
- 🗄️ **[simons-song](https://github.com/lukehollenback/simons-song)**: A simple memory game for iOS, made in Godot.

#### Arcane

_A retro-style MMORPG that is no longer in development._

- 🗄️ **[arcane](https://github.com/lukehollenback/arcane)**: The game client, made in GameMaker.
- 🗄️ **[arcane-server](https://github.com/lukehollenback/arcane-server)**: The game server, written in Go on top of [packet-server](https://github.com/lukehollenback/packet-server).

### ⚙️ Bots & Automation

_Things that run on a schedule or respond to events without someone driving them._

- 🟢 **[scriptable-shortcuts](https://github.com/lukehollenback/scriptable-shortcuts)**: Scripts for Scriptable and Shortcuts on iOS, starting with an alert for big air-pressure changes.
- 🗄️ **[birdcall](https://github.com/lukehollenback/birdcall)**: A Python module and scripts for serverless Twitter bots.
- 🗄️ **[be-happy-bot](https://github.com/lukehollenback/be-happy-bot)**: A simple, expandable Python IRC bot that loads modules on the fly.

### ☁️ Web Services

_Hosted services that pages and other tools call over HTTP._

- 🟢 **[image-proxy](https://github.com/lukehollenback/image-proxy)**: Rounds corners, resizes, and converts images chosen in the URL, written in Rust for Cloudflare Workers, so READMEs and emails can use transformed images with no build step.

### 🧰 Tools & Scripts

_Small utilities that do one job when you run them._

- 🟢 **[aseprite-scripts](https://github.com/lukehollenback/aseprite-scripts)**: Aseprite scripts for tag exports, quick color ramps, and palette remapping.
- 🗄️ **[capulator](https://github.com/lukehollenback/capulator)**: A Go command-line tool that calculates FIFO capital gains on cryptocurrency trades from a CSV ledger.

### 📡 Systems & Networking

_Low-level and network code, including libraries for other projects to build on._

- 🗄️ **[packet-server](https://github.com/lukehollenback/packet-server)** (fork): A small, multi-threaded TCP packet server framework in Go.
- 🗄️ **[bsd-socker](https://github.com/lukehollenback/bsd-socker)**: A packet sniffer for macOS and other BSD-based systems, written in C to be read and learned from.

### 🧪 Research & Experiments

_Projects built mainly to learn something or test an idea._

- 🗄️ **[goose](https://github.com/lukehollenback/goose)**: An educational cryptocurrency trading system in Go, with pluggable algorithms, left partly finished.
- 🗄️ **[genesis](https://github.com/lukehollenback/genesis)**: A simple genetic algorithm in Go that breeds creatures toward an ideal set of traits.

### 🌐 Sites

_Personal and standalone websites. Sites for a specific app belong with that app._

- 🟢 **[lukehollenback.github.io](https://github.com/lukehollenback/lukehollenback.github.io)**: The source for [lukehollenback.me](https://lukehollenback.me), built with Astro.

<sub>🟢 Marks repositories with commits in the last 90 days.</sub><br>
<sub>🗄️ Marks archived repositories, which are kept for reference and no longer updated.</sub><br>
<sub>🔒 Skipped <!-- private-count:start -->8<!-- private-count:end --> private repositories.</sub>

<!-- Left out on purpose: lukehollenback (this profile). -->
<!-- repo-index:end -->

<!-- languages:start -->
## 🔥 Language Heatmap

<p align="center"><picture><source media="(prefers-color-scheme: dark)" srcset="assets/languages-dark.svg"><img src="assets/languages-light.svg" alt="Heatmap of my commits per language, including Markdown and config files, per quarter over the last ten years, with older years combined."></picture></p>
<!-- languages:end -->

---

<p align="center"><sub>🤖 This page was updated by my agents on <!-- updated:start -->2026-12-21 @ 00:38<!-- updated:end --> Mountain Time.</sub></p>
