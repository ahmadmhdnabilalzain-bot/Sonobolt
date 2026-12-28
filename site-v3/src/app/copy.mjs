// Every word of the pages the app serves (sign up, sign in, create, my mixes), English and Arabic, formal register.
// The build writes these into the HTML of each language; the page script reads the same objects for what it shows
// later. The legal ticks, the price and the limits come from the server (statements.py, pricing.py), never from here.
// Server refusals that a status code names are mapped below; the rest keep the server's own English sentence.
// Arabic names and e-mail addresses go in bidi isolates, as the older pages do.

const LRI = '⁦', PDI = '⁩';
const iso = (s) => `${LRI}${s}${PDI}`;
const formats = new Map();
const dateFormat = (locale, opts) => {
  const key = locale + JSON.stringify(opts);
  if (!formats.has(key)) formats.set(key, new Intl.DateTimeFormat(locale, opts));
  return formats.get(key);
};
const TIME = { hour: '2-digit', minute: '2-digit' }, DAY = { day: 'numeric', month: 'long' };
const arSongs = (n) => ({ one: 'أغنية واحدة', two: 'أغنيتان' }[new Intl.PluralRules('ar').select(n)] || `${n} ${new Intl.PluralRules('ar').select(n) === 'few' ? 'أغانٍ' : 'أغنية'}`);
const arLen = (mins) => [Math.floor(mins / 60) ? `${Math.floor(mins / 60)} س` : '', mins % 60 ? `${mins % 60} د` : ''].filter(Boolean).join(' ') || '0 د';
const enLen = (mins) => [Math.floor(mins / 60) ? `${Math.floor(mins / 60)} h` : '', mins % 60 ? `${mins % 60} min` : ''].filter(Boolean).join(' ') || '0 min';          // "1 h 20 min" / "1 س 20 د" everywhere
const enSongs = (n) => `${n} ${n === 1 ? 'song' : 'songs'}`;

export const common = {
  en: {
    net: 'Network error. Please try again.',
    reload: 'Please reload the page and try again.',
    many: 'Too many tries. Please wait a few minutes and try again.',
    busy: 'The mixer is busy with other mixes. Please try again later.',
    tooBig: 'That is more than we can take in one order. Please send fewer or smaller files.',
    type: 'We can only use MP3, WAV, M4A or FLAC files, or a zip of them.',
    fail: 'Something went wrong on our side. Please try again.',
    signedOut: 'Please sign in to continue.',
    terms428: 'Our Terms have changed. Open and accept the new version on your account page, then try again.',
    signOut: 'Sign out', signIn: 'Sign in', signUp: 'Create an account', account: 'Account and deletion', myMixes: 'My mixes',
    startMix: 'Start a mix', loading: 'Loading', retry: 'Try again', signedAs: (n, e) => `Signed in as ⁨${n}⁩ · ${iso(e)}`,
    len: enLen, songs: enSongs,
    hm: (s) => { const h = /(\d+) h/.exec(s), m = /(\d+) min/.exec(s); return enLen((h ? +h[1] : 0) * 60 + (m ? +m[1] : 0)); },
    when: (d) => `${dateFormat('en-GB', TIME).format(d)} on ${dateFormat('en-GB', DAY).format(d)}`,
    day: (d) => dateFormat('en-GB', DAY).format(d),
  },
  ar: {
    net: 'خطأ في الشبكة. يُرجى المحاولة مرة أخرى.',
    reload: 'يُرجى إعادة تحميل الصفحة والمحاولة مرة أخرى.',
    many: 'عدد المحاولات كبير جداً. يُرجى الانتظار بضع دقائق ثم إعادة المحاولة.',
    busy: 'المزج مشغول بمكسات أخرى. يُرجى المحاولة لاحقاً.',
    tooBig: 'هذا أكبر مما يمكننا استقباله في طلب واحد. يُرجى إرسال ملفات أقل أو أصغر.',
    type: 'لا نقبل إلا ملفات MP3 أو WAV أو M4A أو FLAC، أو ملفاً مضغوطاً (zip) منها.',
    fail: 'حدث خطأ من جانبنا. يُرجى المحاولة مرة أخرى.',
    signedOut: 'يُرجى تسجيل الدخول للمتابعة.',
    terms428: 'تغيّرت شروطنا. افتح الإصدار الجديد واقبله في صفحة حسابك، ثم أعد المحاولة.',
    signOut: 'تسجيل الخروج', signIn: 'تسجيل الدخول', signUp: 'إنشاء حساب', account: 'الحساب والحذف', myMixes: 'مكساتي',
    startMix: 'ابدأ مكس', loading: 'جارٍ التحميل', retry: 'حاول مرة أخرى', signedAs: (n, e) => `مسجَّل الدخول باسم ⁨${n}⁩ · ${iso(e)}`,
    len: arLen, songs: arSongs,
    hm: (s) => { const h = /(\d+) h/.exec(s), m = /(\d+) min/.exec(s); return arLen((h ? +h[1] : 0) * 60 + (m ? +m[1] : 0)); },
    when: (d) => `${dateFormat('ar-AE-u-nu-latn', TIME).format(d)}، ${dateFormat('ar-AE-u-nu-latn', DAY).format(d)}`,
    day: (d) => dateFormat('ar-AE-u-nu-latn', DAY).format(d),
  },
};

export const auth = {
  en: {
    upTitle: ['Bring the', 'songs.'], upLede: 'Create your account to start a mix.', inTitle: ['Welcome', 'back.'],
    ip: 'We record your IP address and approximate location when you sign up and order, to prevent fraud and as evidence. Details in our Privacy Policy.',
    name: 'Full name', phone: 'Mobile number', phoneNote: 'With its country code. We do not verify it.',
    email: 'Email', emailNote: 'Your codes and download links go here.', dob: 'Date of birth', dobNote: 'Sonobolt is for people aged 18 or over.',
    openFirst: 'Open the Terms of Service and the Privacy Policy, then tick the box to accept them.',
    openTerms: 'Open the Terms of Service', openPrivacy: 'Open the Privacy Policy',
    send: 'Email me a code', code: '6-digit code', enterCode: 'Enter your code', confirm: 'Confirm', resend: 'Send a new code', other: 'Use another email',
    sent: (e) => `If ${iso(e)} can be used, we have sent it a 6-digit code. It works for 10 minutes.`,
    toIn: 'Sign in instead', toUp: 'Create an account', already: 'You are signed in.', go: 'Start a mix',
    mName: 'Please enter your name.', mPhone: 'Please enter your mobile number with its country code.', mEmail: 'Please enter a valid email address.',
    mDob: 'Please enter your date of birth.', mOpen: 'Please open the Terms of Service and the Privacy Policy first.',
    mAccept: 'Please tick the box to accept the Terms of Service.', mCode: 'Please enter the 6 digits of your code.',
    under18: 'Sonobolt is only for people aged 18 or over, so we cannot create an account for you. We have not kept the date you entered.',
    badCode: 'That code is not right, or it has expired. Ask for a new code and try again.',
    refused: 'We cannot open an account for this email address.',
  },
  ar: {
    upTitle: ['أحضِر', 'أغانيك.'], upLede: 'أنشئ حسابك لتبدأ مكس.', inTitle: ['أهلاً', 'بعودتك.'],
    ip: 'نسجّل عنوان IP الخاص بك وموقعك التقريبي عند التسجيل وعند الطلب، لمنع الاحتيال ولاستخدامهما دليلاً. التفاصيل في سياسة الخصوصية.',
    name: 'الاسم الكامل', phone: 'رقم الهاتف المحمول', phoneNote: 'مع رمز الدولة. لا نتحقق منه.',
    email: 'البريد الإلكتروني', emailNote: 'تصل إليه رموزك وروابط التنزيل.', dob: 'تاريخ الميلاد', dobNote: 'خدمة Sonobolt مخصصة لمن بلغوا 18 عاماً فأكثر.',
    openFirst: 'افتح شروط الخدمة وسياسة الخصوصية، ثم ضع علامة في المربع لقبولهما.',
    openTerms: 'افتح شروط الخدمة', openPrivacy: 'افتح سياسة الخصوصية',
    send: 'أرسل إليّ رمزاً بالبريد الإلكتروني', code: 'الرمز المكوّن من 6 أرقام', enterCode: 'أدخل الرمز', confirm: 'تأكيد', resend: 'أرسل رمزاً جديداً', other: 'استخدم بريداً إلكترونياً آخر',
    sent: (e) => `إذا كان بالإمكان استخدام ${iso(e)}، فقد أرسلنا إليه رمزاً من 6 أرقام، يصلح لمدة 10 دقائق.`,
    toIn: 'سجّل الدخول بدلاً من ذلك', toUp: 'أنشئ حساباً', already: 'أنت مسجَّل الدخول.', go: 'ابدأ مكس',
    mName: 'يُرجى إدخال اسمك.', mPhone: 'يُرجى إدخال رقم هاتفك المحمول مع رمز الدولة.', mEmail: 'يُرجى إدخال عنوان بريد إلكتروني صحيح.',
    mDob: 'يُرجى إدخال تاريخ ميلادك.', mOpen: 'يُرجى فتح شروط الخدمة وسياسة الخصوصية أولاً.',
    mAccept: 'يُرجى وضع علامة في المربع لقبول شروط الخدمة.', mCode: 'يُرجى إدخال أرقام الرمز الستة.',
    under18: 'خدمة Sonobolt مخصصة لمن بلغوا 18 عاماً فأكثر، ولذلك لا يمكننا إنشاء حساب لك. ولم نحتفظ بالتاريخ الذي أدخلته.',
    badCode: 'هذا الرمز غير صحيح أو انتهت صلاحيته. اطلب رمزاً جديداً وحاول مرة أخرى.',
    refused: 'لا يمكننا فتح حساب لهذا البريد الإلكتروني.',
  },
};

export const create = {
  en: {
    title: 'New mix', gateTitle: 'Sign in to start a mix.', gateLede: 'Your download link goes only to the email of your account.',
    termsGate: 'Our Terms have changed. Open and accept the new version on your account page before you order.', termsGo: 'Open my account page',
    drop: 'Drop songs or a .zip here.', dropTouch: 'Add songs, or a .zip of them.', choose: 'Add songs or a .zip',
    limits: (mb, n, total) => `MP3, WAV, M4A or FLAC, or one .zip with many songs in it. You can add a .zip and single songs together. Up to ${mb} MB per file, ${n} songs and ${total} MB in all.`,
    overTotal: (total) => `That is more than ${total} MB in all. Please send fewer or smaller files.`,
    rights: 'Upload only music you have the right to use this way, such as your own recordings and compositions, or music licensed or commissioned for it. Buying or downloading a song does not by itself give you those rights.', rightsLink: 'See the Terms.',
    keep: 'Please keep this page open until the upload finishes.', count: (n, sz) => `${enSongs(n)} · ${sz}`,
    remove: (n) => `Remove ${n}`, zip: 'zip', all: (n) => `Show all ${n} files`, fewer: 'Show fewer',
    badType: (n) => `We can’t use ${n}. Please choose MP3, WAV, M4A or FLAC.`, tooBig: (n, mb) => `${n} is larger than ${mb} MB.`,
    tooMany: (n) => `You can add up to ${n} files in one order.`, dup: (n) => `${n} is already in the list.`,
    more: 'Add more songs', estLine: (len, total) => `Your mix: about ${len} · ${total}`,
    estHold: (hold) => `We hold exactly ${hold} on your card, charge only the exact length delivered, and release the rest.`,
    guide: (n) => `An hour of mix needs at least ${n} songs. Every song plays for 2 minutes at most, and songs overlap where they hand over, so a few more are often needed.`,
    plays: (n) => `A mix of this length plays about ${enSongs(n)}. If they run longer than we estimate, a few may not fit.`,
    estNote: (a, b) => `An estimate from your songs: most mixes land between ${a} and ${b}. It changes when you add or remove songs.`,
    estWait: 'The estimate appears after upload. We can’t count the songs inside a .zip, or a file this browser can’t read, until they arrive. You still pay only for the exact length we deliver.',
    tooLong: (x, y) => `These songs make a mix of about ${x}; the longest we make is ${y}. Please remove some songs.`,
    priceChanged: 'The price changed after we read your songs. Check the new price, then tick the boxes and place the order again.',
    versionQ: 'Which version?', versionClean: 'Clean', versionExplicit: 'Explicit', sVersion: 'Version',
    moveQ: 'How should it move?',
    tempoOurs: 'Tempo is ours to set: we order your songs for the smoothest flow. Your choice is the energy direction.',
    moves: [['Low to high', 'Low to high: build the energy, end on a peak'], ['High to low', 'High to low: start strong, end calm']],
    reqQ: 'Anything else? Optional.', reqPh: 'Tell us how it should feel. We read English.', reqMax: 'Please keep this under 1,000 characters.',
    cont: 'Confirm', stick: (len, total) => (total ? `about ${len} · ${total}` : len),
    needSongs: 'Add at least two songs to continue.',
    checkH: 'Check your order.', sSongs: 'Songs', sLen: 'Length (estimate)', sMove: 'Movement', sTotal: 'At most',
    toEmail: (e) => `Your download link goes to ${iso(e)}.`, before: 'Before we begin',
    place: 'Place order', back: 'Back',
    payWait: 'You pay for the exact length of the mix we deliver, to the minute. If we don’t deliver, you pay nothing. After you place the order you may be taken to our card payment page, which shows the most that can be held on your card.',
    waitVal: 'Shown after upload',
    pay: (total) => `You pay for the exact length of the mix we deliver, to the minute, and never more than ${total}. If we don’t deliver, you pay nothing. After you place the order you may be taken to our card payment page.`,
    ticks: 'Please tick every box to place your order.',
    uploading: 'Sending your songs', upCount: (a, n) => `${a} of ${n} in`, checking: 'All in. Checking your files. This can take up to a minute and a half.', inTitle: 'Your songs are in.', inLede: 'We’re making your mix now. You can close this page: we’ll email you the moment it’s ready.',
    awaiting: 'Waiting for your payment.', awaitingLede: 'Your mix starts as soon as the payment is confirmed. This can take a minute.', payNow: 'Pay by card',
    ready: 'Your mix is ready.', readyLede: (w) => `This is the only copy. Your link is open until ${w}.`, readyMail: 'Your download link is on its way by email.',
    dl: 'Download your mix', invoice: (n) => `Invoice ${n}`, track: 'Tracklist', tr: (b, k, e) => [b != null ? `${Math.round(b)} BPM` : '', k || '', e != null ? `Energy ${Math.round(e * 10)}` : ''].filter(Boolean).join(' · '),
    estimates: 'BPM, key and energy are our estimates. Key is in Camelot notation.', notes: 'About this mix',
    held: 'One more look.', heldLede: 'Our check flagged parts of this mix, so one of our team is listening before it goes further. They hear it only to judge its quality.',
    failed: 'This mix could not be made.', failedLede: 'You owe nothing. Your invoice is void.',
    withdrawn: 'Order withdrawn. You owe nothing.', withdraw: 'Withdraw from contract here', withdrawQ: 'Stop this order?',
    withdrawD: 'This stops the mix, and you owe nothing for it. You can withdraw until the mix is delivered.', withdrawYes: 'Confirm withdrawal', withdrawNo: 'Keep my order',
    goneT: 'This mix has closed.',
    gone: (w, h) => `This mix is no longer available${w ? ` since ${w}` : ''}: the link stays open for ${h} hours, then the mix is deleted. Your invoice is kept.`,
    notFound: 'We can’t find that mix. Check the link, or open My mixes.', another: 'Start another mix', mixes: 'My mixes',
    placeFail: 'The order did not go through.',
    removed: (n) => `Removed ${n}.`, undo: 'Undo', welcome: 'Your account is ready. Bring the songs.',
  },
  ar: {
    title: 'مكس جديد', gateTitle: 'سجّل الدخول لتبدأ مكس.', gateLede: 'يصل رابط التنزيل إلى بريد حسابك الإلكتروني فقط.',
    termsGate: 'تغيّرت شروطنا. افتح الإصدار الجديد واقبله في صفحة حسابك قبل الطلب.', termsGo: 'افتح صفحة حسابي',
    drop: 'أفلت الأغاني أو ملف .zip هنا.', dropTouch: 'أضف أغاني، أو ملف .zip منها.', choose: 'أضف أغاني أو ملف .zip',
    limits: (mb, n, total) => `MP3 أو WAV أو M4A أو FLAC، أو ملف .zip واحد يضم أغاني كثيرة. يمكنك إضافة ملف .zip وأغانٍ منفردة معاً. حتى ${mb} ميغابايت للملف الواحد، و${n} أغنية، و${total} ميغابايت في المجموع.`,
    overTotal: (total) => `هذا أكثر من ${total} ميغابايت في المجموع. يُرجى إرسال ملفات أقل أو أصغر.`,
    rights: 'لا تحمّل إلا موسيقى يحق لك استعمالها على هذا النحو، مثل تسجيلاتك ومؤلفاتك الخاصة، أو موسيقى مرخّصة أو مُكلَّف بإعدادها لهذا الغرض. ولا يمنحك شراء أغنية أو تنزيلها هذه الحقوق بحد ذاته.', rightsLink: 'راجع الشروط.',
    keep: 'يُرجى إبقاء هذه الصفحة مفتوحة حتى ينتهي التحميل.', count: (n, sz) => `${arSongs(n)} · ${iso(sz)}`,
    remove: (n) => `إزالة ${n}`, zip: 'zip', all: (n) => `عرض كل الملفات (${n})`, fewer: 'عرض أقل',
    badType: (n) => `لا يمكننا استخدام ${n}. يُرجى اختيار MP3 أو WAV أو M4A أو FLAC.`, tooBig: (n, mb) => `${n} أكبر من ${mb} ميغابايت.`,
    tooMany: (n) => `يمكنك إضافة ما يصل إلى ${n} ملفاً في الطلب الواحد.`, dup: (n) => `${n} موجود في القائمة.`,
    more: 'أضف أغاني أخرى', estLine: (len, total) => `مكسك: نحو ${len} · ${iso(total)}`,
    estHold: (hold) => `نحجز ${iso(hold)} بالضبط على بطاقتك، ونحاسبك فقط على المدة الدقيقة التي نسلّمها، ونفرج عن الباقي.`,
    guide: (n) => `تحتاج ساعة من المكس إلى ${n} أغنية على الأقل. وتُعزف كل أغنية دقيقتين على الأكثر، وتتداخل الأغاني عند الانتقال، لذا تلزم غالباً أغانٍ أكثر قليلاً.`,  // We reserve up to hold on your card, and charge you only for the exact length we deliver.
    plays: (n) => `مكس بهذه المدة يتسع لنحو ${arSongs(n)}. وإذا كانت الأغاني أطول مما قدّرنا فقد لا يتسع لبعضها.`,  // A mix of this length plays about n songs. If they run longer than we estimate, a few may not fit.
    estNote: (a, b) => `تقدير من أغانيك: تقع معظم المكسات بين ${a} و${b}. ويتغير عندما تضيف أغاني أو تزيلها.`,  // An estimate from your songs: most mixes fall between a and b. It changes when you add or remove songs.
    estWait: 'يظهر التقدير بعد الرفع. لا يمكننا عدّ الأغاني داخل ملف .zip، أو ملف لا يستطيع هذا المتصفح قراءته، قبل وصولها. وتدفع مع ذلك مقابل المدة الدقيقة التي نسلّمها فقط.',  // The estimate appears after upload. We cannot count the songs inside a .zip, or a file this browser cannot read, before they arrive. You still pay only for the exact length we deliver.
    tooLong: (x, y) => `تصنع هذه الأغاني مكساً مدته نحو ${x}، وأطول مكس نصنعه ${y}. يُرجى حذف بعض الأغاني.`,  // These songs make a mix of about x; the longest mix we make is y. Please remove some songs.
    priceChanged: 'تغيّر السعر بعد أن قرأنا أغانيك. راجع السعر الجديد ثم ضع العلامات وأرسل الطلب من جديد.',  // The price changed after we read your songs. Review the new price, then tick the boxes and send the order again.
    versionQ: 'أي نسخة؟', versionClean: 'نظيفة', versionExplicit: 'صريحة', sVersion: 'النسخة',
    moveQ: 'كيف ينبغي أن يتحرك؟',
    tempoOurs: 'الإيقاع من اختصاصنا: نرتّب أغانيك لأسلس انسياب في المكس. وما تختاره أنت هو اتجاه الطاقة.',
    moves: [['Low to high', 'من الأدنى إلى الأعلى: تصاعد في الطاقة وانتهِ بذروة'], ['High to low', 'من الأعلى إلى الأدنى: ابدأ بقوة وانتهِ هادئاً']],
    reqQ: 'هل من شيء آخر؟ اختياري.', reqPh: 'أخبرنا كيف ينبغي أن يكون الإحساس. نقرأ الإنجليزية.', reqMax: 'يُرجى ألا يتجاوز الطلب 1000 حرف.',
    cont: 'تأكيد', stick: (len, total) => (total ? `نحو ${len} · ${iso(total)}` : len),
    needSongs: 'أضف أغنيتين على الأقل للمتابعة.',
    checkH: 'راجع طلبك.', sSongs: 'الأغاني', sLen: 'المدة (تقدير)', sMove: 'الحركة', sTotal: 'الحد الأقصى',
    toEmail: (e) => `يصل رابط التنزيل إلى ${iso(e)}.`, before: 'قبل أن نبدأ',
    place: 'أرسل الطلب', back: 'رجوع',
    payWait: 'تدفع مقابل المدة المسلَّمة من المكس بالضبط، إلى الدقيقة. وإذا لم نسلّم فلا تدفع شيئاً. بعد إرسال الطلب قد ننقلك إلى صفحة الدفع بالبطاقة، وتعرض أقصى مبلغ يُحجز على بطاقتك.',
    waitVal: 'يظهر بعد الرفع',
    pay: (total) => `تدفع مقابل المدة المسلَّمة من المكس بالضبط، إلى الدقيقة، ولا يتجاوز المبلغ ${iso(total)} أبداً. وإذا لم نسلّم فلا تدفع شيئاً. بعد إرسال الطلب قد ننقلك إلى صفحة الدفع بالبطاقة.`,
    ticks: 'يُرجى وضع علامة في كل مربع لإرسال طلبك.',
    uploading: 'جارٍ إرسال أغانيك', upCount: (a, n) => `وصلت ${a} من ${n}`, checking: 'وصل كل شيء. نفحص ملفاتك الآن، وقد يستغرق ذلك حتى دقيقة ونصف.', inTitle: 'وصلت أغانيك.', inLede: 'نُعدّ مكسك الآن. يمكنك إغلاق هذه الصفحة، وسنرسل إليك رسالة فور جهوزه.',
    awaiting: 'بانتظار دفعك.', awaitingLede: 'يبدأ مكسك فور تأكيد الدفع. قد يستغرق ذلك دقيقة.', payNow: 'ادفع بالبطاقة',
    ready: 'مكسك جاهز.', readyLede: (w) => `هذه هي النسخة الوحيدة. رابطك متاح حتى ${w}.`, readyMail: 'رابط التنزيل في طريقه إليك بالبريد الإلكتروني.',
    dl: 'نزّل مكسك', invoice: (n) => `الفاتورة ${n}`, track: 'قائمة المقاطع', tr: (b, k, e) => [b != null ? `${Math.round(b)} BPM` : '', k || '', e != null ? `الطاقة ${Math.round(e * 10)}` : ''].filter(Boolean).join(' · '),
    estimates: 'الإيقاع (BPM) والمقام والطاقة تقديرات منا. المقام بنظام كاميلوت.', notes: 'عن هذا المكس',
    held: 'استماع إضافي.', heldLede: 'رصد فحصنا أجزاءً من هذا المكس، ولذلك يستمع أحد أفراد فريقنا إليه قبل المتابعة. ويستمع إليه للحكم على جودته فقط.',
    failed: 'تعذّر إعداد هذا المكس.', failedLede: 'لا يترتب عليك شيء. فاتورتك ملغاة.',
    withdrawn: 'تم سحب الطلب. لا يترتب عليك شيء.', withdraw: 'انسحب من العقد هنا', withdrawQ: 'إيقاف هذا الطلب؟',
    withdrawD: 'يوقف هذا إعداد المكس ولا يترتب عليك شيء. يمكنك الانسحاب إلى حين تسليم المكس.', withdrawYes: 'أكّد الانسحاب', withdrawNo: 'أبقِ طلبي',
    goneT: 'أُغلق هذا المكس.',
    gone: (w, h) => `لم يعد هذا المكس متاحاً${w ? ` منذ ${w}` : ''}: يبقى الرابط مفتوحاً ${h} ساعة ثم يُحذف المكس. وتُحفظ فاتورتك.`,
    notFound: 'لا نجد هذا المكس. تحقق من الرابط، أو افتح مكساتي.', another: 'ابدأ مكس آخر', mixes: 'مكساتي',
    placeFail: 'لم يتم إرسال الطلب.',
    removed: (n) => `أُزيل ${n}.`, undo: 'تراجع', welcome: 'حسابك جاهز. أحضِر الأغاني.',
  },
};

export const mixes = {
  en: {
    title: 'My mixes', empty: 'No mixes yet. Bring the songs, and your first one will appear here.', error: 'We couldn’t load your mixes.',
    gate: 'Sign in to see your mixes.',
    ready: 'Ready. The link is on its way by email.', pay: 'Waiting for payment', queued: 'Being made', making: 'Being made', held: 'One more look',
    open: (w) => `Open until ${w}`, closed: (d) => `Closed on ${d}`, failed: 'Not delivered. You owe nothing.', withdrawn: 'Withdrawn. You owe nothing.',
    sum: (len, songs, amount) => [len, songs, amount && `AED ${amount}`].filter(Boolean).join(' · '),
    dl: 'Download', payNow: 'Pay by card', watch: 'Open', again: 'Make it again', invoice: 'Invoice',
  },
  ar: {
    title: 'مكساتي', empty: 'لا توجد مكسات بعد. أحضِر أغانيك وسيظهر أول مكس هنا.', error: 'تعذّر تحميل مكساتك.',
    gate: 'سجّل الدخول لترى مكساتك.',
    ready: 'جاهز. الرابط في طريقه إليك بالبريد الإلكتروني.', pay: 'بانتظار الدفع', queued: 'قيد الإعداد', making: 'قيد الإعداد', held: 'استماع إضافي',
    open: (w) => `متاح حتى ${w}`, closed: (d) => `أُغلق في ${d}`, failed: 'لم يُسلَّم. لا يترتب عليك شيء.', withdrawn: 'تم السحب. لا يترتب عليك شيء.',
    sum: (len, songs, amount) => [len, songs, amount && `${amount} درهم`].filter(Boolean).join(' · '),
    dl: 'تنزيل', payNow: 'ادفع بالبطاقة', watch: 'افتح', again: 'أنشئه مرة أخرى', invoice: 'الفاتورة',
  },
};

// The account page: details, a new Terms version, deletion with a fresh code. The wording of what deletion stops and what is
// kept is the older account page's (Privacy Policy sections 4 and 5), carried over word for word.
export const account = {
  en: {
    title: 'Your account', gate: 'Sign in to see your account.', outTitle: 'Delete your account',
    rName: 'Name', rEmail: 'Email', rPhone: 'Mobile', notVerified: 'not verified', rTerms: 'Terms accepted', version: (v) => `version ${v}`,
    termsChanged: 'Our Terms of Service have changed. Open the new version and the Privacy Policy, and tick to accept them before your next order.',
    openTerms: 'Open the Terms of Service', openPrivacy: 'Open the Privacy Policy', acceptNew: 'Accept the new Terms',
    mOpen: 'Please open the Terms of Service and the Privacy Policy first.', mAccept: 'Please tick the box to accept the Terms of Service.',
    deleteTitle: 'Delete your account',
    deleteWhat: 'Deleting your account cancels any unfinished job and refunds it, deletes every song and mix we still hold for you, including a mix you have not downloaded, stops every download link and signs you out everywhere. Your account details are deleted at once. This cannot be undone.',
    keptTitle: 'The law, or our need to bring or defend legal claims, requires us to keep these records, which hold no audio (Privacy Policy, sections 4 and 5):',
    kept: ['Sign-up record (name, email, date of birth, the Terms you accepted, time, IP address and approximate location): 6 years after the account closes, to show that you accepted the Terms and to bring or defend legal claims. The IP address is replaced by a keyed hash after 2 years.',
      'Evidence record of each job (the statements you ticked and a SHA-256 fingerprint of each file): 6 years from the job, to answer copyright complaints and to bring or defend legal claims.',
      'Order record of each job (name, email, IP address, song titles, tracklist): 6 years from the job, to answer questions and complaints and to bring or defend legal claims. The IP address is replaced by a keyed hash after 2 years.',
      'Invoices: 7 years after the end of their year, under UAE tax and accounting law.',
      'Deletion log (SHA-256 fingerprint, size and time of each deleted file, no file names): 6 years, as proof that the audio was deleted.'],
    deleteOut: 'To delete your account, sign in and use this page, or write to support@sonobolt.com from your account’s email address.',
    deleteStart: 'Delete my account', deleteConfirm: 'Delete my account permanently', cancel: 'Cancel', code: '6-digit code',
    deleteWarn: (u, w) => `We have emailed you a code to confirm.${u ? ` ${u} unfinished job${u === 1 ? '' : 's'} will be cancelled and refunded.` : ''}${w ? ` ${w} mix${w === 1 ? ' is' : 'es are'} still waiting for you to download: download ${w === 1 ? 'it' : 'them'} first, as deleting your account deletes ${w === 1 ? 'it' : 'them'} for good.` : ''}`,
    mCode: 'Please enter the 6 digits of your code.', badCode: 'That code is not right, or it has expired. Ask for a new code and try again.',
    deletedTitle: 'Your account is deleted', deletedText: 'We have deleted your account details and any audio we still held, stopped your download links and signed you out everywhere. The records listed in our Privacy Policy, section 5, stay for their periods.',
  },
  ar: {
    title: 'حسابك', gate: 'سجّل الدخول لترى حسابك.', outTitle: 'حذف حسابك',
    rName: 'الاسم', rEmail: 'البريد الإلكتروني', rPhone: 'الهاتف المحمول', notVerified: 'غير متحقَّق منه', rTerms: 'الشروط المقبولة', version: (v) => `الإصدار ${iso(v)}`,
    termsChanged: 'تغيّرت شروط الخدمة. افتح الإصدار الجديد وسياسة الخصوصية، ثم ضع علامة في المربع لقبولهما قبل طلبك التالي.',
    openTerms: 'افتح شروط الخدمة', openPrivacy: 'افتح سياسة الخصوصية', acceptNew: 'اقبل الشروط الجديدة',
    mOpen: 'يُرجى فتح شروط الخدمة وسياسة الخصوصية أولاً.', mAccept: 'يُرجى وضع علامة في المربع لقبول شروط الخدمة.',
    deleteTitle: 'حذف حسابك',
    deleteWhat: 'يؤدي حذف حسابك إلى إلغاء أي طلب لم يكتمل ورد مبلغه، وحذف كل أغنية ومكس ما زلنا نحتفظ بهما لك، بما في ذلك مكس لم تنزّله، وإيقاف كل رابط تنزيل، وتسجيل خروجك من جميع الأجهزة. وتُحذف بيانات حسابك فوراً. ولا يمكن التراجع عن ذلك.',
    keptTitle: 'يُلزمنا القانون بالاحتفاظ بالسجلات التالية، أو تقتضي ذلك حاجتنا إلى المطالبة بالحقوق والدعاوى القانونية أو الدفاع عنها، وهي لا تحتوي على أي ملف صوتي (سياسة الخصوصية، القسمان 4 و5):',
    kept: ['سجل التسجيل (الاسم والبريد الإلكتروني وتاريخ الميلاد والشروط التي قبلتها والوقت وعنوان IP والموقع التقريبي): 6 سنوات بعد إغلاق الحساب، لإثبات قبولك للشروط وللمطالبة بالحقوق والدعاوى القانونية أو الدفاع عنها. ويُستبدل بعنوان IP بعد سنتين بصمةٌ رقمية مُولَّدة بمفتاح سري.',
      'سجل الإثبات لكل طلب (الإقرارات التي وضعت علامة عليها و«البصمة الرقمية (SHA-256)» لكل ملف): 6 سنوات من تاريخ الطلب، للرد على شكاوى حقوق المؤلف وللمطالبة بالحقوق والدعاوى القانونية أو الدفاع عنها.',
      'سجل الطلب لكل طلب (الاسم والبريد الإلكتروني وعنوان IP وعناوين الأغاني وقائمة المقاطع): 6 سنوات من تاريخ الطلب، للرد على الاستفسارات والشكاوى وللمطالبة بالحقوق والدعاوى القانونية أو الدفاع عنها. ويُستبدل بعنوان IP بعد سنتين بصمةٌ رقمية مُولَّدة بمفتاح سري.',
      'الفواتير: 7 سنوات بعد نهاية سنتها، وفقاً لقوانين الضرائب والمحاسبة في دولة الإمارات.',
      'سجل الحذف («البصمة الرقمية (SHA-256)» لكل ملف محذوف وحجمه ووقت حذفه، دون أسماء الملفات): 6 سنوات، إثباتاً لحذف الملفات الصوتية.'],
    deleteOut: 'لحذف حسابك، سجّل الدخول واستخدم هذه الصفحة، أو راسلنا على support@sonobolt.com من عنوان البريد الإلكتروني لحسابك.',
    deleteStart: 'احذف حسابي', deleteConfirm: 'احذف حسابي نهائياً', cancel: 'إلغاء', code: 'الرمز المكوّن من 6 أرقام',
    deleteWarn: (u, w) => `أرسلنا إليك رمزاً بالبريد الإلكتروني للتأكيد.${u ? (u === 1 ? ' سيُلغى طلب واحد غير مكتمل ويُرد مبلغه.' : ` عدد الطلبات غير المكتملة التي ستُلغى ويُرد مبلغها: ${u}.`) : ''}${w ? (w === 1 ? ' ما زال مكس واحد بانتظار تنزيلك: نزّله أولاً، فحذف حسابك يحذفه نهائياً.' : ` عدد المكسات التي ما زالت بانتظار تنزيلك: ${w}. نزّلها أولاً، فحذف حسابك يحذفها نهائياً.`) : ''}`,
    mCode: 'يُرجى إدخال أرقام الرمز الستة.', badCode: 'هذا الرمز غير صحيح أو انتهت صلاحيته. اطلب رمزاً جديداً وحاول مرة أخرى.',
    deletedTitle: 'حُذف حسابك', deletedText: 'حذفنا بيانات حسابك وأي ملفات صوتية كنا ما زلنا نحتفظ بها، وأوقفنا روابط التنزيل، وسجّلنا خروجك من جميع الأجهزة. وتبقى السجلات المذكورة في القسم 5 من سياسة الخصوصية للمدد المحددة لها.',
  },
};
