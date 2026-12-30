"""The texts people see, in English and Arabic. English is in the code; this table has the Arabic. Nothing here goes to the AI.

say('Key {n} is added.', n=2) reads as English everywhere, so the log and the memory stay in English, and shown() turns it into Arabic at the last moment."""
import ctypes, re

AR = {
    # the popup
    'AI prompt': 'طلب للذكاء الاصطناعي', 'for Claude, ChatGPT': 'Claude وChatGPT', 'as an email': 'كرسالة بريد', 'Proofread': 'تدقيق لغوي', 'Rewrite': 'إعادة صياغة', 'Friendly': 'أسلوب ودّي', 'Professional': 'أسلوب مهني',
    'Deeper prompt': 'طلب أعمق', 'with blanks to fill': 'بفراغات تملؤها', 'Going deeper…': 'جارٍ التعمّق…',
    'Concise': 'اختصار', 'Summary': 'ملخّص', 'Key points': 'النقاط الرئيسية', 'Table': 'جدول', 'Translate': 'ترجمة', 'to English': 'إلى الإنجليزية', 'to Arabic': 'إلى العربية',
    'in English': 'بالإنجليزية', 'in Arabic': 'بالعربية', 'Changed text': 'النص المعدَّل', 'New text': 'نص جديد',
    'Say what to change': 'اكتب التعديل الذي تريده', 'Say what to write': 'اكتب ما تريد كتابته', 'Or say what to change': 'أو اكتب التعديل الذي تريده',
    'Nothing is selected. Type what you want written.': 'لم تحدّد أي نص. اكتب ما تريد كتابته.',
    'This is a password box, so nothing is read here.': 'هذه خانة كلمة مرور، لذلك لا يُقرأ منها شيء.', 'Bold, italic or underline in it will be lost.': 'سيختفي منه الخط الغامق أو المائل أو التسطير.',
    'Read the text around it: on': 'قراءة النص المحيط: مفعّلة', 'Read the text around it: off': 'قراءة النص المحيط: متوقفة', 'Memory: on': 'الذاكرة: مفعّلة', 'Memory: off': 'الذاكرة: متوقفة',
    'Answer in English instead: on': 'النتيجة بالإنجليزية: نعم', 'Answer in English instead: off': 'النتيجة بالإنجليزية: لا', 'Answer in Arabic instead: on': 'النتيجة بالعربية: نعم', 'Answer in Arabic instead: off': 'النتيجة بالعربية: لا',
    'Open': 'فتح', 'Keys': 'المفاتيح', 'Writing…': 'جارٍ الكتابة…', 'Changing it…': 'جارٍ التعديل…', 'Reading it…': 'جارٍ القراءة…', 'Making it clearer…': 'جارٍ التوضيح…', 'Rewriting…': 'جارٍ إعادة الصياغة…', 'Translating…': 'جارٍ الترجمة…',
    'It is slow right now. Still trying…': 'الخدمة بطيئة الآن. ما زالت المحاولة جارية…',
    # a result
    'Close': 'إغلاق', 'Copy': 'نسخ', 'Copied': 'تم النسخ', 'Insert': 'إدراج', 'Replace': 'استبدال', 'Send': 'إرسال', 'Ask for a change': 'اطلب تعديلًا', 'Try again': 'أعد المحاولة',
    'The selected text changed, so nothing was replaced.': 'تغيّر النص المحدّد، لذلك لم يُستبدل شيء.', "This text can't be edited here, so nothing was replaced.": 'لا يمكن تعديل هذا النص هنا، لذلك لم يُستبدل شيء.',
    'The place it came from changed. Use Copy, then paste it where you want it.': 'تغيّر المكان الذي جاء منه النص. اضغط «نسخ» ثم الصقه حيث تريد.',
    'There is no text to work with.': 'لا يوجد نص للعمل عليه.', 'That is too much text for one go ({n} characters). Select less than {most}.': 'النص أطول من اللازم لمرة واحدة ({n} حرف). حدّد أقل من {most}.',
    'The AI did not return a usable result, so your text was left as it is. Try again.': 'لم يُرجع الذكاء الاصطناعي نتيجة صالحة، فبقي نصك كما هو. أعد المحاولة.',
    'The AI did not return a prompt that keeps everything you asked for, so your text was left as it is. Try again.': 'لم يُرجع الذكاء الاصطناعي طلبًا يحافظ على كل ما كتبته، فبقي نصك كما هو. أعد المحاولة.',
    'The AI did not return a usable result. Try again.': 'لم يُرجع الذكاء الاصطناعي نتيجة صالحة. أعد المحاولة.', 'Something went wrong, so your text was left as it is. Try again.': 'حدث خطأ، فبقي نصك كما هو. أعد المحاولة.',
    # the keys
    'Your keys.': 'مفاتيحك.', 'Your key.': 'مفتاحك.', 'Add your key.': 'أضف مفتاحك.', 'New key': 'مفتاح جديد', 'Paste': 'لصق', 'Save': 'حفظ', 'Remove': 'إزالة', '{name}, key {n}': '{name}، المفتاح {n}',
    'Add another key and it steps in when one stops. Gemini goes first, then Groq, then OpenRouter.': 'أضف مفتاحًا آخر ليحلّ محلّ أي مفتاح يتوقف. الترتيب: Gemini أولًا، ثم Groq، ثم OpenRouter.',
    'Open one of these and sign in. The free plans are enough.': 'افتح إحدى هذه الخدمات وسجّل الدخول. الخطة المجانية تكفي.', 'Choose Create API key, then copy the key.': 'اختر Create API key ثم انسخ المفتاح.', 'Come back here and paste it.': 'عُد إلى هنا والصقه.',
    'Keys stay on this PC, locked to your Windows account. What you rewrite goes to the service that answers. Free plans may use it to improve their products, so keep passwords and confidential text out.':
        'تبقى المفاتيح على هذا الجهاز ومقفلة بحسابك في Windows. النص الذي تعيد صياغته يُرسل إلى الخدمة التي تجيب، وقد تستخدمه الخطط المجانية لتحسين منتجاتها، فلا تُدخل كلمات مرور أو نصوصًا سرية.',
    '{name}, ends in {tail}': '{name}، آخره {tail}', 'No key copied yet. Copy it first, then press Paste.': 'لم تنسخ مفتاحًا بعد. انسخه أولًا ثم اضغط «لصق».', 'Checking it…': 'جارٍ التحقق منه…', 'Checking…': 'جارٍ التحقق…', 'In use': 'مستخدم الآن', 'Ready to step in': 'جاهز عند الحاجة',
    'Refused, needs a new key': 'مرفوض، ويلزم مفتاح جديد', 'Spending cap reached': 'بلغ حد الإنفاق', "Today's limit used up": 'استُنفد حد اليوم', 'Free models not allowed yet': 'النماذج المجانية غير مسموح بها بعد',
    'Raise cap': 'رفع الحد', 'Billing': 'الفوترة', 'Add credit': 'إضافة رصيد', 'Allow': 'السماح', 'Key {n}: {what}': 'المفتاح {n}: {what}', '{n} keys need a look': 'مفاتيح تحتاج إلى مراجعة: {n}', 'A key needs a look': 'مفتاح يحتاج إلى مراجعة',
    'Removed from this PC.': 'أُزيل من هذا الجهاز.', 'That does not look like a key. A key is one long line of letters and numbers, without spaces.': 'هذا لا يبدو مفتاحًا. المفتاح سطر طويل واحد من الحروف والأرقام دون مسافات.',
    'This key is already here.': 'هذا المفتاح موجود بالفعل.', 'Key {n} is added. It steps in when another one stops.': 'أُضيف المفتاح {n}. سيعمل عندما يتوقف مفتاح آخر.', 'Add a key first.': 'أضف مفتاحًا أولًا.',
    'Key {n} ({who}, ends in {tail})': 'المفتاح {n} ({who}، آخره {tail})', 'The {who} key that ends in {tail}': 'مفتاح {who} الذي آخره {tail}', '{what} {key} took over.': '{what} وبدأ العمل بدلًا منه: {key}.', 'Your key ': 'مفتاحك ', ' ': ' ',
    'is refused by {by}, so it needs a new one.': 'رفضته {by}، فاستبدله بمفتاح جديد.', 'has reached its spending limit, or has no credit left.': 'بلغ حد الإنفاق أو نفد رصيده.', "has used up today's limit.": 'استنفد حد اليوم.',
    'cannot use free models until they are allowed in the privacy settings of OpenRouter.': 'لا يمكنه استخدام النماذج المجانية قبل السماح بها في إعدادات الخصوصية في OpenRouter.',
    'has reached the monthly spending cap of its Google project.': 'بلغ حد الإنفاق الشهري لمشروعه في Google.', ' Add another key, or raise the limit.': ' أضف مفتاحًا آخر أو ارفع الحد.', ' Add another key, or try again tomorrow.': ' أضف مفتاحًا آخر أو أعد المحاولة غدًا.',
    'This is not a key from Gemini, Groq or OpenRouter, so it was not sent anywhere.': 'هذا ليس مفتاحًا من Gemini أو Groq أو OpenRouter، لذلك لم يُرسل إلى أي مكان.',
    'This key works, but its Google project has reached its monthly spending cap, so it would not help now. Take a key from another project, or raise the cap.': 'هذا المفتاح يعمل، لكن مشروعه في Google بلغ حد الإنفاق الشهري، فلن يفيد الآن. خذ مفتاحًا من مشروع آخر أو ارفع الحد.',
    '{who} cannot be reached. Check the internet connection.': 'تعذّر الوصول إلى {who}. تحقّق من اتصال الإنترنت.', 'Google does not offer Gemini in the country you are in.': 'لا تتيح Google خدمة Gemini في البلد الذي أنت فيه.',
    'None of your {n} keys works right now. Add another one, or see below what is wrong.': 'لا يعمل أي من مفاتيحك الآن (عددها {n}). أضف مفتاحًا آخر، أو انظر أدناه إلى السبب.', '{who} does not accept this key.': 'لا تقبل {who} هذا المفتاح.', ' It says: {why}': ' الرد: {why}',
    'The limit is reached for now. Try again in a minute.': 'بلغت الحد المسموح مؤقتًا. أعد المحاولة بعد دقيقة.', 'The AI is not answering properly right now. Try again in a minute.': 'الذكاء الاصطناعي لا يجيب كما ينبغي الآن. أعد المحاولة بعد دقيقة.',
    # the shortcut
    'Shortcut': 'الاختصار', 'Ready. Try it once.': 'جاهز. جرّبه مرة.', 'Your shortcut.': 'اختصارك.', 'Change': 'تغيير', 'Cancel': 'إلغاء', 'Done': 'تم', 'It works.': 'إنه يعمل.',
    'Select text in any program and press the shortcut.': 'حدّد نصًا في أي برنامج واضغط الاختصار.', 'Press a number: 1 makes a message to an AI clearer, 2 fixes mistakes, 3 rewrites, 0 translates. Ctrl+Z undoes it.': 'اضغط رقمًا: 1 يوضّح رسالة إلى الذكاء الاصطناعي، و2 يصحّح الأخطاء، و3 يعيد الصياغة، و0 يترجم. وللتراجع اضغط Ctrl+Z.',
    'Your rewrites are not kept, unless you turn that on under Memory.': 'لا تُحفظ نصوصك إلا إذا فعّلت ذلك في «الذاكرة».', 'Fill its memory from your AI': 'املأ ذاكرته من مساعدك الذكي',
    "ReDrafted sits by the clock. If you don't see it, click the ^ arrow there. It is in the Start menu too. Right-click the icon for your keys, this shortcut and Exit.": 'تجد ReDrafted بجانب الساعة. إن لم تره فاضغط السهم ^ هناك. وهو في قائمة ابدأ أيضًا. انقر الأيقونة بالزر الأيمن للوصول إلى المفاتيح وهذا الاختصار والخروج.',
    'Another program is using {combo}. Choose another one.': 'يستخدم برنامج آخر {combo}. اختر اختصارًا غيره.', 'Another program already uses {name}. Choose another one.': 'يستخدم برنامج آخر {name} بالفعل. اختر اختصارًا غيره.', 'Press it now, to see if it gets here.': 'اضغطه الآن لنرى إن كان يصل إلى هنا.',
    'If you pressed it and nothing changed here, another program is taking it. Choose Change and pick another one.': 'إن ضغطته ولم يتغير شيء هنا، فهناك برنامج آخر يأخذه. اضغط «تغيير» واختر غيره.',
    'Press the keys you want, for example Ctrl + Shift + E.': 'اضغط المفاتيح التي تريدها، مثل Ctrl + Shift + E.', 'Nothing yet. If you pressed something, another program is taking it. Try a different one.': 'لا شيء بعد. إن ضغطت شيئًا فهناك برنامج آخر يأخذه. جرّب غيره.',
    'Use Ctrl, Alt or Shift with a letter, a number or Space. F1 to F12 also work.': 'استخدم Ctrl أو Alt أو Shift مع حرف أو رقم أو Space. وتصلح أيضًا المفاتيح من F1 إلى F12.', 'Alt+F4 closes programs. Choose another one.': 'الاختصار Alt+F4 يغلق البرامج. اختر غيره.', 'Hold Ctrl or Alt with Space.': 'اضغط Ctrl أو Alt مع Space.',
    'With a letter or a number, hold two of Ctrl, Alt and Shift. One alone belongs to other programs.': 'مع الحرف أو الرقم اضغط اثنين من Ctrl وAlt وShift، فالواحد وحده تستخدمه برامج أخرى.',
    # updates
    'Update': 'تحديث', 'ReDrafted {version} is out.': 'صدر ReDrafted {version}.', 'Updated to {version}.': 'تم التحديث إلى {version}.', 'The update did not finish.': 'لم يكتمل التحديث.', 'Later': 'لاحقًا', 'Open the download page': 'فتح صفحة التنزيل',
    'You have {have}. Your keys, notes and shortcut stay as they are.': 'لديك الإصدار {have}. تبقى مفاتيحك وملاحظاتك واختصارك كما هي.', 'Your keys, notes and shortcut are as you left them.': 'مفاتيحك وملاحظاتك واختصارك كما تركتها.', '{why} You still have {have}.': '{why} ما زال لديك الإصدار {have}.',
    'Installing. ReDrafted closes and comes back by itself.': 'جارٍ التثبيت. سيُغلق ReDrafted ثم يعود وحده.', 'Downloading… {n}%': 'جارٍ التنزيل… {n}%', 'Downloading…': 'جارٍ التنزيل…', 'Windows did not let the setup start.': 'لم يسمح Windows ببدء التثبيت.',
    'There is no newer version right now.': 'لا يوجد إصدار أحدث الآن.', 'The download led to an unsafe address, so it was stopped.': 'قاد التنزيل إلى عنوان غير آمن، لذلك أُوقف.', 'The download did not work. Check your connection, then try again.': 'لم ينجح التنزيل. تحقّق من اتصالك ثم أعد المحاولة.',
    'The file did not arrive whole, so nothing was installed. Try again.': 'لم يصل الملف كاملًا، لذلك لم يُثبَّت شيء. أعد المحاولة.', 'The setup could not finish.': 'لم يتمكن التثبيت من الاكتمال.',
    # filling the memory
    'Memory': 'الذاكرة', 'Let your AI fill it in.': 'دع مساعدك الذكي يملؤها.', 'What should it keep?': 'ما الذي تحتفظ به؟', 'Copy prompt': 'نسخ الطلب', 'Paste answer': 'لصق الإجابة', 'Copy the prompt. It says nothing about you.': 'انسخ الطلب. لا يذكر شيئًا عنك.',
    'Send it to the AI you use most, such as ChatGPT, Claude or Gemini. Then copy its answer.': 'أرسله إلى الذكاء الاصطناعي الذي تستخدمه أكثر، مثل ChatGPT أو Claude أو Gemini. ثم انسخ إجابته.', 'Come back here and paste it. You choose what is kept.': 'عُد إلى هنا والصقها. أنت تختار ما يُحفظ.',
    'The answer stays on this PC. What you keep goes along with your rewrites to the AI service that does them.': 'تبقى الإجابة على هذا الجهاز. وما تحتفظ به يُرسل مع نصوصك إلى خدمة الذكاء الاصطناعي التي تعيد صياغتها.', 'Write it yourself': 'اكتبها بنفسك',
    'Nothing found for: {boxes}.': 'لم يوجد شيء في: {boxes}.', 'Add': 'إضافة', 'Add {n} line': 'إضافة سطر واحد', 'Add {n} lines': 'إضافة الأسطر ({n})',
    'Nothing is copied yet. Copy the answer of your AI first, then press Paste.': 'لم تنسخ شيئًا بعد. انسخ إجابة مساعدك الذكي أولًا ثم اضغط «لصق».', 'This is still the prompt. Paste it into your AI, copy its answer, then press Paste.': 'هذا هو الطلب نفسه. الصقه في مساعدك الذكي وانسخ إجابته ثم اضغط «لصق».',
    'This does not look like the answer. Copy all of it, from REDRAFTED MEMORY to END, then press Paste.': 'هذه لا تبدو الإجابة. انسخها كلها من REDRAFTED MEMORY إلى END ثم اضغط «لصق».',
    'Your AI knows nothing about how you write yet. Try one you have used for longer, or write your notes yourself.': 'لا يعرف مساعدك الذكي شيئًا عن أسلوبك بعد. جرّب واحدًا استخدمته مدة أطول، أو اكتب ملاحظاتك بنفسك.', 'Everything in this answer is already in your memory.': 'كل ما في هذه الإجابة موجود في ذاكرتك بالفعل.',
    'It has an amount in it.': 'فيه مبلغ.', 'It has an address or a number in it.': 'فيه عنوان أو رقم.', 'It may be private.': 'قد يكون خاصًا.', 'It is long.': 'إنه طويل.', 'This box is nearly full.': 'هذه الخانة شبه ممتلئة.',
    # the memory
    'What it knows about you.': 'ما يعرفه عنك.', 'Undo': 'تراجع', 'Recent rewrites': 'النصوص الأخيرة', 'Clear': 'مسح', 'Add something to remember': 'أضف شيئًا ليتذكره', 'Turn on': 'تفعيل', 'Turn off': 'إيقاف',
    'Names': 'الأسماء', 'How you write': 'أسلوبك في الكتابة', 'Who you write to': 'من تكتب إليهم', 'Languages': 'اللغات', 'When you write to AI': 'عندما تكتب إلى الذكاء الاصطناعي', 'Added by you': 'أضفته أنت',
    'People, companies and projects, spelled right': 'أشخاص وشركات ومشاريع بكتابتها الصحيحة', 'Short sentences, no exclamation marks': 'جمل قصيرة بلا علامات تعجب', 'My manager: short and formal. My team: friendly': 'مديري: مختصر ورسمي. فريقي: ودّي',
    'Spanish: formal in emails, relaxed in chats': 'الإنجليزية: رسمية في البريد، بسيطة في المحادثات', 'Names of your projects and tools': 'أسماء مشاريعك وأدواتك',
    'Off. {n} from before are still on this PC, but not used.': 'متوقف. ما زالت نصوص سابقة على هذا الجهاز ({n}) لكنها لا تُستخدم.',
    'Off, so nothing is kept. Turn it on to keep your last 20 on this PC, so new ones match your wording. They are saved as plain text.': 'متوقف، فلا يُحفظ شيء. فعّله للاحتفاظ بآخر 20 نصًا على هذا الجهاز لتشبه النصوص الجديدة أسلوبك. تُحفظ نصًا عاديًا غير مشفّر.',
    '{n} kept on this PC. Only related ones go along with a rewrite.': 'محفوظ على هذا الجهاز: {n}. لا يُرسل مع النص إلا ما له صلة به.', 'None yet. They are added as you rewrite.': 'لا شيء بعد. تُضاف كلما أعدت صياغة نص.',
    '{n} line added from your AI.': 'أُضيف سطر واحد من مساعدك الذكي.', '{n} lines added from your AI.': 'الأسطر المضافة من مساعدك الذكي: {n}.', 'Your own AI may know this already.': 'قد يعرف مساعدك الذكي هذا بالفعل.', 'Fill again': 'املأها ثانية', 'Fill it from your AI': 'املأها من مساعدك الذكي',
    'Used in every rewrite. Click to turn it off.': 'تُستخدم في كل نص. اضغط لإيقافها.', 'Off. Click to use it in rewrites again.': 'متوقفة. اضغط لاستخدامها من جديد.',
    # by the clock
    'Update to {version}': 'التحديث إلى {version}', 'Exit (stays off until you open it again)': 'خروج (يبقى مغلقًا حتى تفتحه من جديد)', '\nSelect text, then {combo}': '\nحدّد نصًا ثم اضغط {combo}', '\nAnother program is using {combo}': '\nيستخدم برنامج آخر {combo}',
    'ReDrafted cannot start on this PC.\n\nThe reason is in {path}': 'لا يمكن تشغيل ReDrafted على هذا الجهاز.\n\nالسبب في الملف {path}',
    # the setup window; share/build.py puts these in
    'Update {0}': 'تحديث {0}', '{0} setup': 'تثبيت {0}', 'Remove {0}': 'إزالة {0}', 'Install': 'تثبيت', 'Installing…': 'جارٍ التثبيت…', 'Removing…': 'جارٍ الإزالة…', 'Installs for you only. No admin rights needed.': 'يُثبَّت لك وحدك. لا يحتاج إلى صلاحيات المسؤول.',
    'This replaces the version on this PC with {0}. Your key and notes stay as they are.': 'يستبدل هذا الإصدار الموجود على الجهاز بالإصدار {0}. يبقى مفتاحك وملاحظاتك كما هي.',
    'Select text in any program, press Ctrl+Space, and pick what to do with it: make a message to an AI clearer, fix mistakes, rewrite, translate or summarise.\n\nIt works with your own free key from Gemini, Groq or OpenRouter. The next page shows how to get one.':
        'حدّد نصًا في أي برنامج واضغط Ctrl+Space ثم اختر ما تريد: توضيح رسالة إلى الذكاء الاصطناعي، أو تصحيح الأخطاء، أو إعادة الصياغة، أو الترجمة، أو التلخيص.\n\nيعمل بمفتاحك المجاني من Gemini أو Groq أو OpenRouter. الصفحة التالية توضح كيف تحصل عليه.',
    'Version {0} is running. Select text and press your shortcut: Ctrl+Space, unless you changed it.': 'الإصدار {0} يعمل الآن. حدّد نصًا واضغط اختصارك: Ctrl+Space ما لم تغيّره.', 'It did not work: {0}': 'لم ينجح ذلك: {0}', "Open Microsoft's download": 'فتح صفحة التنزيل من Microsoft',
    'This takes ReDrafted off this PC.': 'يزيل هذا ReDrafted من الجهاز.', 'ReDrafted is removed.': 'أُزيل ReDrafted.', 'Also delete my key and notes': 'احذف مفتاحي وملاحظاتي أيضًا',
    'This needs 64-bit Windows 10 or 11.': 'يحتاج هذا إلى Windows 10 أو 11 بإصدار 64 بت.', 'This needs .NET Framework 4.7.2 or later. Run Windows Update, then try again.': 'يحتاج هذا إلى .NET Framework 4.7.2 أو أحدث. شغّل Windows Update ثم أعد المحاولة.',
    "Windows is missing Microsoft's WebView2, which draws the popup. Install it from Microsoft, then run this again.": 'ينقص Windows مكوّن WebView2 من Microsoft الذي يعرض النافذة. ثبّته من Microsoft ثم شغّل هذا الملف من جديد.',
    'Another copy of ReDrafted is already running on this PC, so this one was not installed. Exit it from its icon by the clock first.': 'تعمل نسخة أخرى من ReDrafted على هذا الجهاز، لذلك لم تُثبَّت هذه. أغلق الأخرى أولًا من أيقونتها بجانب الساعة.',
    'The old version, {0}, could not be removed. Remove it in Windows Settings, then run this again. Your key and notes stay.': 'تعذّرت إزالة الإصدار القديم {0}. أزله من إعدادات Windows ثم شغّل هذا الملف من جديد. يبقى مفتاحك وملاحظاتك.',
    'The old version could not be replaced. Restart the PC, then run this again.': 'تعذّر استبدال الإصدار القديم. أعد تشغيل الجهاز ثم حاول من جديد.', 'It is installed, but it did not start. The reason is in {0}': 'تم التثبيت لكنه لم يبدأ. السبب في الملف {0}',
}
RTL, LANGS = {'ar'}, ('en', 'ar')
lang = 'en'


def windows():
    """The language Windows itself is shown in."""
    return 'ar' if ctypes.WinDLL('kernel32').GetUserDefaultUILanguage() & 0x3FF == 1 else 'en'


def use(name=''):
    global lang
    lang = name if name in LANGS else windows()
    return lang


class Text(str):
    """English, that also knows its Arabic."""
    ar = ''

    def __new__(cls, en, ar):
        s = super().__new__(cls, en)
        s.ar = ar
        return s

    def __str__(self): return self                       # so that str(exception) still knows it
    def __add__(self, more): return Text(super().__add__(more), self.ar + (more.ar if isinstance(more, Text) else more))
    def __reduce__(self): return Text, (str.__str__(self), self.ar)


def aside(value):
    """A value inside an Arabic sentence. Latin ones get a mark on each side, or "Ctrl + E" would be shown back to front."""
    s = value.ar if isinstance(value, Text) else str(value)
    return f'\u200e{s}\u200e' if re.search('[A-Za-z]', s) and not re.search('[ء-ي]', s) else s


def say(text, **fields):
    ar = AR.get(text, text)
    return Text(text.format(**fields), ar.format(**{k: aside(v) for k, v in fields.items()})) if fields else Text(text, ar)


def known(text):
    """A text that was stored or comes from the setup: in Arabic when the table has it."""
    return text if isinstance(text, Text) or text not in AR else say(text)


def shown(x):
    """What goes to the page or to Windows, in the language of the user. What the user or an AI wrote is no Text and stays as it is."""
    if isinstance(x, dict):
        return {k: shown(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [shown(v) for v in x]
    return (x.ar if lang == 'ar' else str.__str__(x)) if isinstance(x, Text) else x
