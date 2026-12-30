# ReDrafted

A small rewriting and translating tool for Windows. Select text in almost any program, press **Ctrl+Space** and choose what to do with it. Nothing runs until you press the shortcut. It works in English and Arabic, and the app itself is in both languages.

Some programs take Ctrl+Space before it reaches ReDrafted. The first page asks you to press it once, so you know it works, and you can choose another shortcut there or later: right-click the tray icon and choose Shortcut.

| Key | Option | What it does |
|---|---|---|
| 1 | AI prompt | Writes a message to Claude, ChatGPT or another AI again, clearer and in the order things must happen. A short one stays plain sentences; a longer one starts with its goal |
| Shift+1 | Deeper prompt | Always Goal, Context, Action and Output, with blanks such as `[who is it?]` to fill in for what the AI would have to guess |
| 2 | Proofread | Corrects spelling, punctuation and grammar, and changes nothing else |
| 3 | Rewrite | The same message, said better: it starts with what the reader must do or know |
| 4 | Friendly | A warmer tone that asks instead of orders |
| 5 | Professional | Polished business writing |
| 6 | Concise | As short as it can be |
| 7 to 9 | Summary, Key points, Table | The result opens in a window |
| 0 | Translate | Arabic becomes English, English becomes Arabic |

Switch on "Answer in English instead" (or Arabic) in the popup, and options 2 to 9 answer in the other language that one time: a rough Arabic note becomes a professional English email in one step.

**[Download the setup file](https://github.com/mosallamyzz-pixel/ReDrafted/releases/latest)** for 64-bit Windows 10 or 11. It needs no Python and no admin rights. It is not signed, so Windows shows "Windows protected your PC" the first time: choose More info, then Run anyway.

From version 1.7 on it tells you when a new version is out, with what changed and an Update button. Nothing is downloaded or installed before you press it.

You can also type a request of your own, or type what you want written when nothing is selected. Ctrl+Z undoes a replacement. The new text goes in without bold, italic or underline, and the popup tells you when that matters.

## Emails
In Outlook, Thunderbird, Gmail and other web mail, Rewrite, Friendly and Professional write a whole email: "Dear Nora," or "Hi Nora," on top, and "Best regards," or "Thank you," below. The name comes from your text, and your own name is left to your signature. What is already there is not added again. The subject line and texts under 6 words stay as they are. In a chat your text stays a message.

## Language
ReDrafted follows the language of Windows. To switch, use the link **العربية** or **English** at the bottom of the popup, or at the top of the pages for the memory, the keys and the shortcut. It is in the tray menu too. Your selected text and what you typed stay. In Arabic everything is laid out from right to left.

## Memory
ReDrafted writes more like you when it knows your names, your style and who you write to. The AI you already use may know that. On the Memory page, choose **Fill it from your AI**:

1. Copy the prompt. It is the same for everyone and says nothing about you.
2. Send it to ChatGPT, Claude, Gemini or another AI, and copy its answer.
3. Paste the answer and tick what to keep.

Only new lines are offered, and your own notes stay as they are. Lines that look private come without a tick. Undo takes the added lines out again, until you edit a note or restart. You can also write everything yourself.

## What it checks
Every reply is checked, whichever service wrote it. When one fails, the AI is told what was wrong and asked again, up to three times; the last try goes to another model when there is one. A reply that changed the meaning is never used in place of your text: if no reply kept it, your text stays as it was and the popup says so.

- Numbers of two or more digits, links and email addresses are still there.
- No names or numbers were added.
- A "don't", "only", "before" or day was not lost, and no urgency was invented.
- A "maybe" did not become a fact, "only if" did not become "if", and "before Thursday" did not become "by Thursday".
- The text stayed in its own Arabic dialect, unless you chose Professional.
- A translation is really in the other language.
- Rewrite, Friendly and Professional really changed the wording, also of a short email.
- The person you write to, short forms such as PR, and a polite request are still there.
- A short AI prompt was not cut into titled parts, and no part says the same thing twice.
- In Deeper prompt, your own message passes the same checks as in AI prompt. What the AI would have to guess is only ever a blank in [brackets], and one with a number you did not give is dropped. The last line of the prompt tells the AI to ask about the blanks you left.
- In AI prompt and Deeper prompt, pasted errors, emails, tables and code come back word for word.

These checks catch common mistakes, not every one. Read the result before you send it.

## Keys
It needs your own API key from [Gemini](https://aistudio.google.com/apikey), [Groq](https://console.groq.com/keys) or [OpenRouter](https://openrouter.ai/settings/keys). Their free plans are enough to start with. Right-click the tray icon and choose Keys to add more than one: when a key is refused or at its limit, the next one takes over within the same rewrite.

- Gemini goes first, then Groq, then OpenRouter. English rewrites go to Groq first, because it is as good there and much faster. For Arabic Groq goes last, because it tends to turn dialect into formal Arabic.
- On OpenRouter it only asks for free models.
- Keys are encrypted for your Windows account and stay on your PC.

## Privacy
The selected text, your memory notes and, if you keep recent rewrites, up to 3 related ones go to the AI service that answers. "Read the text around it" is off by default; when it is on, up to 2,500 characters before the selection go along too. Free plans may use what you send to improve their products, so keep passwords and confidential text out.

When you fill the memory from your own AI, ReDrafted does not contact that AI: you copy and paste. The prompt asks it to leave private things out, but check the lines before you keep them.

The memory (names, how you write) is kept as plain text in a file on your PC and can be read, changed or turned off in the app. Your last 20 rewrites are only kept there when you turn that on. The log never contains your text.

The installed app asks GitHub once a day whether there is a new version. That request holds nothing about you or your text; GitHub sees your internet address, as with any visit.

## Run it from the source
You need 64-bit Windows 10 or 11 and Python 3.12.

```powershell
pip install pywebview
python app.py
```

The first time, it asks for a key. Notes, keys and the log are in `%LOCALAPPDATA%\ReDrafted`. Stop it with Exit in the tray menu, or with `python app.py --quit`.

## Build the setup file
```powershell
python share/build.py
```

The version number is in `update.py`. This makes `share\ReDrafted Setup.exe`, which needs no Python and no admin rights. The build stops if the packed app does not load, or if it finds your keys, your user folder or a name from your memory in it. The file is not signed, so Windows shows a warning before it runs.

## Tests
```powershell
python tests/test_engine.py
python tests/test_fill.py
python tests/test_translate.py
python tests/test_words.py
python tests/test_deeper.py
python tests/test_goal.py
python tests/test_rewrites.py
python tests/test_checks.py
python tests/test_mail.py
python tests/test_structure.py
```

They run offline and do not touch your keys or your memory.

## Files
| File | What it is |
|---|---|
| `app.py` | The program: popup, tray icon, shortcut |
| `engine.py` | Options, memory, AI services, the three tries |
| `rewrites.py` | What the AI is told for keys 2 to 0, with examples in both languages |
| `mail.py` | The greeting and closing of an email |
| `checks.py` | What a reply may not change, and what each key must do |
| `prompts.py` | The instruction and checks for AI prompt |
| `fill.py` | The prompt for your own AI, and reading its answer |
| `keyfile.py` | Saves the keys, encrypted |
| `win.py`, `uia.py` | Keys, clipboard and windows; reading the selection |
| `ui/` | The popup and the pages |
| `share/` | The setup file and what builds it |

## Licence
[MIT](LICENSE). The fonts and libraries that come with it keep their own licences: see `share/other-licences.txt`, and `licences.txt` in the installed app.
