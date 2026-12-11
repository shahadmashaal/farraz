"""Knowledge-base seed: categories, Saudi regions, sources, recycling rules.

Sources are real public references. General rules derive from US EPA public
guidance (acceptance is programme-dependent). The Saudi local rule cites the
National Center for Waste Management (MWAN) and is deliberately cautious
(check_locally) rather than claiming facility acceptance.
"""
import datetime
import os
from sqlalchemy.orm import Session
from .db import (WasteCategory, Region, InformationSource, RecyclingRule, User)
from .auth import hash_password

V = datetime.date(2026, 12, 2)  # verification date of this seed

CATEGORIES = [
    ("cardboard", "Cardboard", "كرتون", True),
    ("glass", "Glass", "زجاج", True),
    ("metal", "Metal", "معدن", True),
    ("paper", "Paper", "ورق", True),
    ("plastic", "Plastic", "بلاستيك", True),
    ("trash", "General / non-recyclable waste", "نفايات عامة غير قابلة للتدوير", True),
    ("organic", "Organic / food waste", "نفايات عضوية أو بقايا طعام", False),  # not a model class
]

SOURCES = [
    ("US Environmental Protection Agency (EPA)", "How Do I Recycle: Common Recyclables",
     "https://www.epa.gov/recycle/how-do-i-recycle-common-recyclables"),
    ("US Environmental Protection Agency (EPA)", "Standardized Terms for Materials Accepted by Municipal Recycling Programs",
     "https://www.epa.gov/circulareconomy/standardized-terms-materials-accepted-municipal-recycling-programs"),
    ("US Environmental Protection Agency (EPA)", "Composting at Home",
     "https://www.epa.gov/recycle/composting-home"),
    ("National Center for Waste Management (MWAN), Saudi Arabia", "MWAN official portal",
     "https://www.mwan.gov.sa"),
]

REGIONS = [
    ("Riyadh", "الرياض", "Saudi Arabia"),
    ("Jeddah", "جدة", "Saudi Arabia"),
    ("Bisha", "بيشة", "Saudi Arabia"),
]

# (category_key, acceptance_status, action_en, action_ar, prep_en, prep_ar, source_idx)
GENERAL_RULES = [
    ("paper", "recyclable_with_prep",
     "Recycle via the paper and cardboard stream where a programme accepts it.",
     "أعد تدويره عبر مسار الورق والكرتون حيثما يوجد برنامج يقبله.",
     "Keep paper clean and dry; remove plastic wrapping and food-soiled parts.",
     "حافظ على الورق نظيفًا وجافًا، وأزل الأغلفة البلاستيكية والأجزاء الملوثة بالطعام.", 0),
    ("cardboard", "recyclable_with_prep",
     "Recycle via the paper and cardboard stream where a programme accepts it.",
     "أعد تدويره عبر مسار الورق والكرتون حيثما يوجد برنامج يقبله.",
     "Flatten boxes and remove tape and staples; keep dry. Greasy parts (e.g. pizza boxes) go to general waste.",
     "افرد الكرتون وأزل الشريط اللاصق والدبابيس وحافظ عليه جافًا. الأجزاء الدهنية (مثل علب البيتزا) توضع في النفايات العامة.", 0),
    ("plastic", "check_locally",
     "Plastic acceptance depends on the resin type and the local programme; confirm locally before recycling.",
     "قبول البلاستيك يعتمد على نوع الراتنج والبرنامج المحلي؛ تحقق محليًا قبل إعادة التدوير.",
     "Empty and rinse containers; caps and pumps may need separation. Bags and films are usually not accepted in curbside streams.",
     "أفرغ العبوات واشطفها؛ قد يلزم فصل الأغطية والمضخات. الأكياس والأغلفة الرقيقة لا تُقبل عادةً في مسارات الجمع المنزلي.", 1),
    ("glass", "check_locally",
     "Glass bottles and jars are recyclable in many programmes; confirm local acceptance first.",
     "القوارير والمرطبانات الزجاجية قابلة لإعادة التدوير في برامج كثيرة؛ تحقق من القبول المحلي أولًا.",
     "Rinse containers. Ceramics, mirrors and heat-resistant glass are not accepted with container glass.",
     "اشطف العبوات. الخزف والمرايا والزجاج المقاوم للحرارة لا تُقبل مع زجاج العبوات.", 1),
    ("metal", "recyclable",
     "Metal cans and tins are widely recyclable via the metal stream.",
     "العلب والصفائح المعدنية قابلة لإعادة التدوير على نطاق واسع عبر مسار المعادن.",
     "Empty and rinse; labels may stay on. Do not include pressurised aerosol cans unless the programme allows them.",
     "أفرغ واشطف؛ يمكن إبقاء الملصقات. لا تُدخل علب الرش المضغوطة إلا إذا سمح البرنامج بذلك.", 0),
    ("trash", "not_recyclable",
     "This item belongs in general waste. Do not place it in a recycling stream, to avoid contaminating recyclables.",
     "هذا العنصر يوضع في النفايات العامة. لا تضعه في مسار إعادة التدوير حتى لا تلوث المواد القابلة للتدوير.",
     "If the item mixes several materials, separate what you can; the rest goes to general waste.",
     "إذا كان العنصر مركّبًا من مواد متعددة فافصل ما تستطيع، والباقي يوضع في النفايات العامة.", 0),
    ("organic", "compost",
     "Food scraps and organic waste are best handled by composting or a dedicated organic-waste route.",
     "بقايا الطعام والنفايات العضوية يُفضَّل التعامل معها بالتسميد أو عبر مسار مخصص للنفايات العضوية.",
     "Keep organics out of the recycling stream; they contaminate paper and other recyclables.",
     "أبقِ المواد العضوية بعيدة عن مسار إعادة التدوير؛ فهي تلوث الورق والمواد الأخرى.", 2),
]

LOCAL_RULES = [
    # (category_key, region_name, acceptance_status, action_en, action_ar, prep_en, prep_ar, source_idx)
    ("plastic", "Riyadh", "check_locally",
     "In Saudi Arabia, plastic acceptance varies by municipality and collection point. Confirm with your municipality or MWAN guidance before placing plastics in a recycling container.",
     "في السعودية، يختلف قبول البلاستيك حسب البلدية ونقاط الجمع. تحقق من البلدية أو من إرشادات المركز الوطني لإدارة النفايات (موان) قبل وضع البلاستيك في حاوية إعادة التدوير.",
     "Empty and rinse containers; follow any sorting instructions posted at the collection point.",
     "أفرغ العبوات واشطفها، واتبع تعليمات الفرز الموضحة عند نقطة الجمع.", 3),
    ("paper", "Riyadh", "check_locally",
     "Paper recycling services in Saudi cities depend on the local collector; confirm the nearest accepted drop-off or pickup option.",
     "خدمات إعادة تدوير الورق في المدن السعودية تعتمد على الجهة الجامعة محليًا؛ تحقق من أقرب نقطة تسليم أو خدمة جمع معتمدة.",
     "Keep paper clean and dry.",
     "حافظ على الورق نظيفًا وجافًا.", 3),
]

def seed(db: Session):
    admin_password = os.environ.get("FARRAZ_ADMIN_PASSWORD", "Admin#123")
    if os.environ.get("RENDER") == "true":
        if not os.environ.get("FARRAZ_JWT_SECRET"):
            raise RuntimeError("Set FARRAZ_JWT_SECRET on Render.")
        if len(admin_password) < 12 or admin_password == "Admin#123":
            raise RuntimeError("Set FARRAZ_ADMIN_PASSWORD to a unique password of at least 12 characters on Render.")
    if db.query(WasteCategory).first():
        return  # already seeded
    cats = {}
    for key, en, ar, sup in CATEGORIES:
        c = WasteCategory(category_key=key, name_en=en, name_ar=ar, is_supported=sup)
        db.add(c); db.flush(); cats[key] = c
    srcs = []
    for pub, title, url in SOURCES:
        s = InformationSource(publisher=pub, title=title, url=url, last_verified_date=V)
        db.add(s); db.flush(); srcs.append(s)
    regs = {}
    for en, ar, country in REGIONS:
        r = Region(region_name=en, region_name_ar=ar, country=country)
        db.add(r); db.flush(); regs[en] = r
    for key, status, a_en, a_ar, p_en, p_ar, si in GENERAL_RULES:
        db.add(RecyclingRule(category_id=cats[key].category_id, region_id=None,
                             source_id=srcs[si].source_id, scope_level="general",
                             acceptance_status=status, disposal_action_en=a_en,
                             disposal_action_ar=a_ar, preparation_en=p_en,
                             preparation_ar=p_ar, last_verified_date=V))
    for key, region, status, a_en, a_ar, p_en, p_ar, si in LOCAL_RULES:
        db.add(RecyclingRule(category_id=cats[key].category_id, region_id=regs[region].region_id,
                             source_id=srcs[si].source_id, scope_level="local",
                             acceptance_status=status, disposal_action_en=a_en,
                             disposal_action_ar=a_ar, preparation_en=p_en,
                             preparation_ar=p_ar, last_verified_date=V))
    db.add(User(email="admin@farraz.sa", password_hash=hash_password(admin_password),
                display_name="Administrator", role="admin"))
    db.commit()
