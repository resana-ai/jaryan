"""Made-up sources and postings for the browser journey; README.md says how to use it."""

import asyncio
import sys
from datetime import UTC, timedelta
from email.utils import format_datetime
from xml.sax.saxutils import escape

from jaryan_common.clock import utcnow
from jaryan_common.db import dispose, session_factory
from jaryan_common.models import Source, SourcePolicy
from sqlalchemy import select

SOURCES = [
    ("karbin", "کاربین", "karbin.example", True),
    ("forsat", "فرصت شغلی", "forsat.example", True),
    ("avand-careers", "استخدام آوند", "avand.example", False),
]
J = [  # source, hours ago, title, company, place, text
 ("karbin",2,"طراح محصول ارشد","آوند","تهران","برای تیم پرداخت به یک طراح محصول ارشد نیاز داریم.\n\nکارهای شما:\n- گفت‌وگو با کاربران و ساخت نمونهٔ اولیه\n- طراحی در فیگما و همراهی با تیم فنی\n\nتمام وقت، هیبرید. حقوق ۶۰ تا ۸۰ میلیون تومان."),
 ("avand-careers",5,"طراح محصول ارشد","آوند","تهران","برای تیم پرداخت به یک طراح محصول ارشد نیاز داریم.\n\nکارهای شما:\n- گفت‌وگو با کاربران و ساخت نمونهٔ اولیه\n- طراحی در فیگما و همراهی با تیم فنی\n\nتمام وقت، هیبرید. حقوق ۶۰ تا ۸۰ میلیون تومان."),
 ("karbin",4,"برنامه‌نویس پایتون","نمونه‌پرداز","اصفهان","به یک برنامه‌نویس با تجربهٔ Python و Django و PostgreSQL نیاز داریم.\n\nتمام وقت، دورکاری. حقوق ۵۰ تا ۷۰ میلیون تومان."),
 ("karbin",9,"حسابدار ارشد","بازرگانی سرو","کرج","ثبت اسناد، بستن حساب‌ها و تهیهٔ گزارش ماهانه. تسلط بر اکسل لازم است.\n\nتمام وقت، حضوری. حقوق ۴۰ تا ۵۰ میلیون تومان."),
 ("forsat",12,"کارشناس پشتیبانی مشتری","راهبان","مشهد","پاسخ‌گویی به مشتریان از راه تلفن و چت. شیفت عصر.\n\nپاره وقت، دورکاری. حقوق ۲۰ تا ۲۵ میلیون تومان."),
 ("forsat",20,"توسعه‌دهندهٔ فرانت‌اند ارشد","لوح","تهران","توسعهٔ رابط کاربری با React و TypeScript. آشنایی با Git لازم است.\n\nتمام وقت، هیبرید. حقوق ۷۰ تا ۹۰ میلیون تومان."),
 ("karbin",30,"کارشناس سئو","نشر برگ","شیراز","بررسی کلمه‌های کلیدی، سئو محتوا و گزارش هفتگی.\n\nقراردادی، دورکاری. حقوق ۲۵ تا ۳۵ میلیون تومان."),
 ("avand-careers",50,"کارشناس منابع انسانی","آوند","تهران","هماهنگی مصاحبه‌ها، پروندهٔ همکاران و همراهی با همکاران تازه.\n\nتمام وقت، حضوری."),
 ("forsat",70,"کارآموز حسابداری","بازرگانی سرو","کرج","آشنایی با اکسل کافی است و بقیه را آموزش می‌دهیم.\n\nکارآموزی، حضوری."),
 ("karbin",90,"مدیر فروش منطقهٔ شمال","پخش باران","رشت","راهبری تیم فروش شش‌نفره و گفت‌وگو با فروشگاه‌ها.\n\nتمام وقت، حضوری. حقوق ۵۵ تا ۷۵ میلیون تومان."),
 ("forsat",26,"تایپ در منزل با درآمد بالا",None,"تهران","کار بسیار آسان در منزل با حقوق بالا. ارتباط فقط از طریق تلگرام."),
 ("forsat",28,"بسته‌بندی در منزل",None,"تهران","کار بسیار آسان در منزل با حقوق بالا. واریز بیعانه پیش از شروع لازم است. ارتباط فقط از طریق تلگرام."),
 ("karbin",130,"مهندس داده","نمونه‌پرداز","تهران","ساخت خط لولهٔ داده با Kafka و SQL و Docker.\n\nتمام وقت، دورکاری. حقوق ۸۰ تا ۱۰۰ میلیون تومان."),
 ("forsat",200,"گرافیست","نشر برگ","شیراز","طراحی جلد و شبکه‌های اجتماعی با فتوشاپ و ایلوستریتور.\n\nپروژه ای، دورکاری."),
 ("karbin",420,"تکنسین برق ساختمان","سازه‌گستر","تبریز","نصب تابلو و سیم‌کشی ساختمان‌های مسکونی.\n\nقراردادی، حضوری. حقوق ۳۵ تا ۴۵ میلیون تومان."),
 ("karbin",800,"مترجم انگلیسی","نشر برگ","تهران","ترجمهٔ کتاب‌های عمومی.\n\nپاره وقت، دورکاری."),
]

async def sources():
    from app.collector import store
    from app.connectors.feeds import parse_xml

    async with session_factory()() as s:
        for slug, name, domain, full in SOURCES:
            if (await s.execute(select(Source).where(Source.slug == slug))).scalar_one_or_none():
                continue
            now = utcnow()
            s.add(Source(slug=slug, name=name, kind="rss", access_mode="partnership_feed", url=f"https://{domain}/feed.xml", domain=domain, status="active", last_fetched_at=now - timedelta(minutes=12),
                policy=SourcePolicy(allowed_access_modes=["partnership_feed"], tos_reviewed_at=now, redistribution=True, display_full_text=full)))
        await s.commit()
        for source in (await s.execute(select(Source))).scalars():
            print(source.slug, await store(s, source, parse_xml(feed(source.slug), source.url)))
        await s.commit()
    await dispose()

def feed(slug):
    items, now = "", utcnow().replace(tzinfo=UTC)
    for n, (src, hours, title, company, place, text) in enumerate(J):
        if src == slug:
            items += f"<item><title>{escape(title)}</title><link>https://{slug.split('-')[0]}.example/jobs/{n + 1}</link><guid>{n + 1}</guid><location>{place}</location>" + (f"<company>{company}</company>" if company else "") + f"<pubDate>{format_datetime(now - timedelta(hours=hours))}</pubDate><description>{escape(text)}</description></item>"
    return (f'<rss version="2.0"><channel>{items}</channel></rss>').encode()

async def jobs():
    from app.pipeline.processor import drain

    print("jobs", await drain(session_factory()))
    await dispose()


sys.path.insert(0, ".")  # the service whose "app" package is used is the working directory
asyncio.run({"sources": sources, "jobs": jobs}[sys.argv[1]]())
