"""科普系统种子数据：RBAC、管理员、灾种、分类、示例内容、场所与题库。"""
import hashlib
from datetime import timedelta
from typing import Dict, List
from uuid import NAMESPACE_URL, uuid5

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import hash_password
from app.core.utils import utcnow
from app.models.civic import (
    Activity,
    Badge,
    Banner,
    Category,
    Content,
    DictItem,
    DictType,
    Disaster,
    Exam,
    FileRecord,
    Guide,
    News,
    Permission,
    Place,
    PlaceCategory,
    PointRule,
    PromoColumn,
    Question,
    QuizActivity,
    Role,
    Supply,
    SystemConfig,
    User,
)

PERMISSIONS: List[tuple] = [
    ("cms:content:read", "查看科普内容", "cms"),
    ("cms:content:write", "编辑科普内容", "cms"),
    ("cms:content:review", "审核科普内容", "cms"),
    ("cms:taxonomy:manage", "管理灾种与分类", "cms"),
    ("cms:promotion:manage", "管理轮播与活动", "cms"),
    ("place:place:manage", "管理避难场所", "place"),
    ("quiz:manage", "管理题库与答题活动", "quiz"),
    ("feedback:manage", "处理用户反馈", "feedback"),
    ("statistics:read", "查看统计数据", "statistics"),
    ("file:manage", "管理文件", "file"),
    ("system:user:manage", "管理用户", "system"),
    ("system:role:manage", "管理角色权限", "system"),
    ("system:config:manage", "管理系统配置", "system"),
    ("system:log:read", "查看系统日志", "system"),
    ("profile:read", "查看个人资料", "profile"),
]

ROLE_DEFS: Dict[str, dict] = {
    "public_user": {
        "name": "普通公众",
        "description": "前台注册用户",
        "permissions": ["profile:read"],
    },
    "content_editor": {
        "name": "内容编辑",
        "description": "维护科普内容草稿",
        "permissions": ["cms:content:read", "cms:content:write"],
    },
    "content_reviewer": {
        "name": "内容审核员",
        "description": "审核并发布科普内容",
        "permissions": ["cms:content:read", "cms:content:review"],
    },
    "place_manager": {
        "name": "避难场所管理员",
        "description": "维护避难场所信息",
        "permissions": ["place:place:manage"],
    },
    "quiz_manager": {
        "name": "答题活动管理员",
        "description": "维护题库、试卷与答题活动",
        "permissions": ["quiz:manage"],
    },
    "feedback_handler": {
        "name": "反馈处理员",
        "description": "处理公众反馈",
        "permissions": ["feedback:manage"],
    },
    "system_admin": {
        "name": "系统管理员",
        "description": "拥有全部后台权限",
        "permissions": [item[0] for item in PERMISSIONS],
    },
}


def seed_rbac(db: Session) -> Dict[str, Role]:
    permission_map = {item.code: item for item in db.query(Permission).all()}
    for code, name, module in PERMISSIONS:
        if code not in permission_map:
            permission = Permission(code=code, name=name, module=module)
            db.add(permission)
            permission_map[code] = permission
    db.flush()

    role_map = {item.code: item for item in db.query(Role).all()}
    for code, spec in ROLE_DEFS.items():
        role = role_map.get(code)
        if role is None:
            role = Role(
                code=code,
                name=spec["name"],
                description=spec["description"],
                is_system=(code == "system_admin"),
            )
            db.add(role)
            role_map[code] = role
        role.permissions = [permission_map[p] for p in spec["permissions"]]
    db.flush()

    admin_phone = (settings.seed_admin_phone or "").strip() or None
    admin = db.query(User).filter(User.username == settings.seed_admin_username).first()
    if admin is None:
        if admin_phone and db.query(User).filter(User.phone == admin_phone).first() is not None:
            admin_phone = None
        admin = User(
            username=settings.seed_admin_username,
            phone=admin_phone,
            password_hash=hash_password(settings.seed_admin_password),
            nickname=settings.seed_admin_nickname,
            user_type="admin",
            status="active",
        )
        db.add(admin)
    elif not admin.phone and admin_phone:
        conflict = (
            db.query(User)
            .filter(User.phone == admin_phone, User.id != admin.id)
            .first()
        )
        if conflict is None:
            admin.phone = admin_phone
    admin.roles = [role_map["system_admin"]]
    db.flush()
    return role_map


def seed_taxonomy(db: Session) -> Dict[str, Disaster]:
    disasters = [
        ("earthquake", "地震", "掌握地震避险与自救互救知识", "地震是地壳快速释放能量过程中造成的振动，常伴随余震和次生灾害。"),
        ("flood", "洪涝", "暴雨、洪水与城市内涝防范", "强降雨可能引发河流洪水、山洪和城市内涝，需关注预警并提前转移。"),
        ("typhoon", "台风", "台风预警与居家防风措施", "台风带来强风、暴雨和风暴潮，应减少外出并加固门窗和户外设施。"),
        ("landslide", "滑坡泥石流", "山区地质灾害识别与撤离", "强降雨和陡坡地形易诱发滑坡、泥石流，应远离沟谷和危险边坡。"),
        ("lightning", "雷电", "雷雨天气室内外防雷", "雷雨天气应避免在空旷高地、水边和大树下停留，减少使用有线电器。"),
        ("drought", "干旱", "干旱灾害与节水应急", "持续少雨会导致水资源短缺和农业受损，应科学储水、节约用水。"),
    ]
    disaster_map = {item.code: item for item in db.query(Disaster).all()}
    for index, (code, name, summary, description) in enumerate(disasters, start=1):
        if code not in disaster_map:
            disaster = Disaster(
                code=code,
                name=name,
                summary=summary,
                description=description,
                sort_order=index,
                enabled=True,
            )
            db.add(disaster)
            disaster_map[code] = disaster
    db.flush()

    categories = [
        ("basics", "防灾常识", 1),
        ("escape", "避险自救", 2),
        ("case", "典型案例", 3),
        ("warning", "预警信息", 4),
        ("supply", "应急物资", 5),
        ("first_aid", "急救知识", 6),
    ]
    category_map = {item.code: item for item in db.query(Category).all()}
    for code, name, sort_order in categories:
        if code not in category_map:
            category = Category(code=code, name=name, sort_order=sort_order, enabled=True)
            db.add(category)
            category_map[code] = category
    db.flush()

    place_categories = [
        ("emergency_shelter", "应急避难场所", 1),
        ("indoor", "室内避险点", 2),
        ("outdoor", "室外避险点", 3),
    ]
    existing_place_categories = {item.code: item for item in db.query(PlaceCategory).all()}
    for code, name, sort_order in place_categories:
        if code not in existing_place_categories:
            item = PlaceCategory(code=code, name=name, sort_order=sort_order)
            db.add(item)
            existing_place_categories[code] = item
    db.flush()
    return disaster_map


def seed_public_demo(db: Session, admin: User, disaster_map: Dict[str, Disaster]) -> None:
    now = utcnow()
    category_map = {item.code: item for item in db.query(Category).all()}
    place_category_map = {item.code: item for item in db.query(PlaceCategory).all()}

    if db.query(Content).first() is None:
        contents = [
            Content(
                title="地震发生时如何科学避险",
                summary="室内躲、室外避、震后有序撤离，掌握地震发生时的关键动作。",
                body=(
                    "地震发生时，如果在室内，应迅速躲在坚固家具旁或承重墙墙角，"
                    "护住头部和颈部，远离窗户、吊灯和玻璃制品。\n\n"
                    "震动停止后，不要乘坐电梯，应沿安全通道有序撤离到开阔地带，"
                    "并注意防范余震。"
                ),
                content_type="article",
                disaster_id=disaster_map["earthquake"].id,
                category_id=category_map["escape"].id,
                status="published",
                author_id=admin.id,
                reviewer_id=admin.id,
                tags=["地震", "避险", "自救"],
                learning_minutes=5,
                published_at=now,
            ),
            Content(
                title="暴雨洪涝来临前的家庭准备清单",
                summary="关注预警信息，提前准备饮用水、照明、药品和重要证件。",
                body=(
                    "收到暴雨或洪涝预警后，应及时关注官方信息，减少不必要外出。\n\n"
                    "家庭可提前准备饮用水、方便食品、手电筒、应急药品和充电设备，"
                    "将重要证件和贵重物品放置在高处，并熟悉附近避难场所路线。"
                ),
                content_type="article",
                disaster_id=disaster_map["flood"].id,
                category_id=category_map["supply"].id,
                status="published",
                author_id=admin.id,
                reviewer_id=admin.id,
                tags=["洪涝", "家庭应急", "物资"],
                learning_minutes=4,
                published_at=now,
            ),
            Content(
                title="社区地震应急疏散演练案例",
                summary="通过常态化演练提升居民避险与互救能力。",
                body=(
                    "某社区组织居民开展地震应急疏散演练，演练内容包括震时就近避险、"
                    "震后沿指定路线撤离、伤员临时救护和物资清点。\n\n"
                    "演练结束后，社区根据发现的问题优化了疏散指示和特殊人群帮扶名单。"
                ),
                content_type="case",
                disaster_id=disaster_map["earthquake"].id,
                category_id=category_map["case"].id,
                status="published",
                author_id=admin.id,
                reviewer_id=admin.id,
                tags=["社区", "应急演练"],
                learning_minutes=3,
                published_at=now,
            ),
        ]
        db.add_all(contents)

    if db.query(Guide).first() is None:
        db.add_all(
            [
                Guide(
                    disaster_id=disaster_map["earthquake"].id,
                    title="地震前：排查隐患与准备应急包",
                    stage="pre",
                    summary="固定高大家具，准备应急包并规划撤离路线。",
                    content="检查家中悬挂物和柜体稳固情况，准备手电、饮用水、急救包，提前熟悉安全出口。",
                    status="published",
                    sort_order=1,
                ),
                Guide(
                    disaster_id=disaster_map["earthquake"].id,
                    title="地震中：就近躲避并保护头颈",
                    stage="during",
                    summary="伏地、遮挡、手抓牢，远离窗户和坠落物。",
                    content="在室内优先躲在坚固家具旁，在室外远离建筑物和电线杆，切勿乘坐电梯。",
                    status="published",
                    sort_order=2,
                ),
                Guide(
                    disaster_id=disaster_map["earthquake"].id,
                    title="地震后：有序撤离与防范余震",
                    stage="after",
                    summary="震动停止后沿安全通道撤离，警惕余震和次生灾害。",
                    content="检查人员伤情，关闭燃气和电源，按照统一指挥前往应急避难场所。",
                    status="published",
                    sort_order=3,
                ),
                Guide(
                    disaster_id=disaster_map["flood"].id,
                    title="洪涝前：关注预警与转移准备",
                    stage="pre",
                    summary="提前了解转移路线，准备应急物资。",
                    content="关注气象和水文预警，低洼地区居民提前做好转移准备。",
                    status="published",
                    sort_order=1,
                ),
            ]
        )

    if db.query(Supply).first() is None:
        db.add_all(
            [
                Supply(
                    disaster_id=disaster_map["earthquake"].id,
                    name="应急手电筒",
                    quantity="1",
                    unit="个",
                    note="选择续航稳定、便于携带的款式",
                    required=True,
                    sort_order=1,
                ),
                Supply(
                    disaster_id=disaster_map["earthquake"].id,
                    name="饮用水",
                    quantity="3",
                    unit="升/人",
                    note="按至少三天需求准备",
                    required=True,
                    sort_order=2,
                ),
                Supply(
                    disaster_id=disaster_map["flood"].id,
                    name="急救药品",
                    quantity="1",
                    unit="套",
                    note="包含常用消毒、包扎和个人常用药",
                    required=True,
                    sort_order=3,
                ),
            ]
        )

    if db.query(Banner).first() is None:
        db.add(
            Banner(
                title="全国防灾减灾日科普专题",
                image_url="",
                link_url=None,
                position="home",
                sort_order=1,
                status="published",
            )
        )

    if db.query(Activity).first() is None:
        db.add(
            Activity(
                title="防灾减灾知识线上答题活动",
                summary="学习避险知识，完成答题检验学习成果。",
                content="围绕地震、洪涝、台风等常见自然灾害开展线上科普答题。",
                location="线上",
                start_at=now - timedelta(days=1),
                end_at=now + timedelta(days=60),
                status="published",
            )
        )

    if db.query(Place).first() is None:
        category = place_category_map["emergency_shelter"]
        db.add_all(
            [
                Place(
                    name="朝阳区应急避难场所",
                    address="北京市朝阳区公园路 1 号",
                    longitude=116.4860,
                    latitude=39.9210,
                    category_id=category.id,
                    capacity=5000,
                    level="区级",
                    contact_phone="010-12345678",
                    open_hours="24 小时",
                    description="具备应急供水、供电、医疗救护和物资储备功能。",
                    facilities=["应急供水", "医疗点", "物资储备", "无障碍通道"],
                    status="published",
                    created_by=admin.id,
                ),
                Place(
                    name="海淀公园应急避难场所",
                    address="北京市海淀区颐和园路 38 号",
                    longitude=116.2890,
                    latitude=39.9850,
                    category_id=category.id,
                    capacity=3000,
                    level="区级",
                    contact_phone="010-87654321",
                    open_hours="24 小时",
                    description="地势开阔，可作为地震等灾害的临时避难场所。",
                    facilities=["应急棚宿区", "医疗点", "广播系统"],
                    status="published",
                    created_by=admin.id,
                ),
            ]
        )

    if db.query(Question).first() is None:
        questions = [
            Question(
                disaster_id=disaster_map["earthquake"].id,
                question_type="single",
                stem="地震发生时，在室内应优先采取哪项措施？",
                options=[
                    {"id": 1, "text": "立即乘坐电梯下楼"},
                    {"id": 2, "text": "躲在坚固家具旁并护住头部"},
                    {"id": 3, "text": "站在窗边观察情况"},
                    {"id": 4, "text": "点燃蜡烛照明"},
                ],
                answer=[2],
                analysis="室内避震应就近躲在坚固家具旁或承重墙墙角，护住头颈，远离窗户和坠落物。",
                difficulty="easy",
                score=20,
            ),
            Question(
                disaster_id=disaster_map["flood"].id,
                question_type="multiple",
                stem="洪涝来临前，家庭应急准备应包括哪些物品？",
                options=[
                    {"id": 1, "text": "饮用水和方便食品"},
                    {"id": 2, "text": "手电筒和充电设备"},
                    {"id": 3, "text": "常用急救药品"},
                    {"id": 4, "text": "大量易燃物品"},
                ],
                answer=[1, 2, 3],
                analysis="应准备饮用水、食品、照明、通信和急救物资，不应存放不必要且危险的易燃物。",
                difficulty="medium",
                score=20,
            ),
            Question(
                disaster_id=disaster_map["typhoon"].id,
                question_type="judge",
                stem="台风预警期间，应尽量减少外出并加固门窗。",
                options=[
                    {"id": 1, "text": "正确"},
                    {"id": 2, "text": "错误"},
                ],
                answer=[1],
                analysis="台风期间应减少外出，关好门窗，及时收回或加固阳台易坠物品。",
                difficulty="easy",
                score=20,
            ),
        ]
        db.add_all(questions)
        db.flush()
    else:
        questions = db.query(Question).order_by(Question.id).limit(3).all()

    if db.query(Exam).first() is None and questions:
        exam = Exam(
            title="防灾减灾基础知识测验",
            description="包含地震、洪涝、台风三类常见灾害基础题。",
            question_ids=[item.id for item in questions],
            pass_score=40,
            duration_minutes=10,
        )
        db.add(exam)
        db.flush()
        db.add(
            QuizActivity(
                exam_id=exam.id,
                title="防灾减灾知识线上答题活动",
                description="完成答题，检验防灾避险知识掌握情况。",
                start_at=now - timedelta(days=1),
                end_at=now + timedelta(days=60),
                max_attempts=3,
                pass_score=40,
                status="published",
            )
        )


SEED_ASSETS = {
    "cover_earthquake_safety": ("cover", "jpg"),
    "cover_flood_prep": ("cover", "jpg"),
    "cover_case_earthquake_drill": ("cover", "jpg"),
    "cover_typhoon_prep": ("cover", "jpg"),
    "cover_typhoon_travel": ("cover", "jpg"),
    "cover_landslide_identify": ("cover", "jpg"),
    "cover_landslide_rain": ("cover", "jpg"),
    "cover_lightning_safety": ("cover", "jpg"),
    "cover_lightning_home": ("cover", "jpg"),
    "cover_drought_water": ("cover", "jpg"),
    "cover_drought_crops": ("cover", "jpg"),
    "cover_case_flood_drain": ("cover", "jpg"),
    "cover_case_typhoon_evac": ("cover", "jpg"),
    "cover_case_landslide_evac": ("cover", "jpg"),
    "cover_case_lightning_school": ("cover", "jpg"),
    "cover_case_drought_supply": ("cover", "jpg"),
    "cover_news_shelter": ("cover", "jpg"),
    "cover_news_winter": ("cover", "jpg"),
    "cover_news_quiz": ("cover", "jpg"),
    "banner_national_day": ("banner", "jpg"),
    "cover_activity_quiz_online": ("cover", "jpg"),
    "cover_quiz_winter_1": ("cover", "jpg"),
    "cover_quiz_winter_2": ("cover", "jpg"),
    "place_chaoyang_1": ("place", "jpg"),
    "place_chaoyang_2": ("place", "jpg"),
    "place_haidian_1": ("place", "jpg"),
    "place_haidian_2": ("place", "jpg"),
    "place_wangjing_1": ("place", "jpg"),
    "place_wangjing_2": ("place", "jpg"),
    "place_olympic_1": ("place", "jpg"),
    "place_olympic_2": ("place", "jpg"),
    "icon_earthquake": ("other", "png"),
    "icon_flood": ("other", "png"),
    "icon_typhoon": ("other", "png"),
    "icon_landslide": ("other", "png"),
    "icon_lightning": ("other", "png"),
    "icon_drought": ("other", "png"),
    "icon_badge_learning": ("other", "png"),
    "icon_badge_quiz": ("other", "png"),
    "icon_badge_guardian": ("other", "png"),
    "share_default": ("cover", "jpg"),
    "icon_site_logo": ("other", "png"),
}


def seed_asset_url(slug: str) -> str:
    scene, ext = SEED_ASSETS[slug]
    file_id = uuid5(NAMESPACE_URL, f"natdis/seed/{scene}/{slug}")
    return f"/files/civic/{scene}/{file_id}.{ext}"


GUIDE_DEFS = [
    ("earthquake", "pre", "地震前：排查隐患与准备应急包", "固定高大家具，准备应急包并规划撤离路线。",
     "检查家中高柜、书架和吊灯是否固定，重物尽量放在低处，床边不要悬挂重物。\n\n"
     "准备家庭应急包，放入饮用水、方便食品、手电筒、急救药品、口哨和重要证件复印件，并提前熟悉两条以上撤离路线。\n\n"
     "与家人约定震后集合地点，了解社区应急避难场所位置和联系方式。"),
    ("earthquake", "during", "地震中：就近躲避并保护头颈", "伏地、遮挡、手抓牢，远离窗户和坠落物。",
     "在室内应迅速蹲下，躲在坚固桌子或承重墙墙角旁，用双手或软垫护住头部和颈部，抓住桌腿保持稳定。\n\n"
     "远离窗户、吊灯、镜子和高大家具，不要乘坐电梯，也不要跳楼逃生。\n\n"
     "在室外应远离建筑物、电线杆、广告牌和围墙，前往开阔地带蹲下避险。"),
    ("earthquake", "after", "地震后：有序撤离与防范余震", "震动停止后沿安全通道撤离，警惕余震和次生灾害。",
     "主震停止后迅速检查自身和身边人员伤情，关闭燃气阀门和电源总闸，防止火灾等次生灾害。\n\n"
     "沿安全通道有序撤离到开阔地带或指定应急避难场所，不乘坐电梯，不返回室内取财物。\n\n"
     "关注官方发布的余震提示，远离受损建筑、山体和河道。"),
    ("flood", "pre", "洪涝前：关注预警与转移准备", "提前了解转移路线，准备应急物资。",
     "密切关注气象、水文预警和社区通知，低洼地区、地下空间和河道附近居民提前做好转移准备。\n\n"
     "准备饮用水、方便食品、常用药品、手电筒、充电宝和防水袋，将证件和贵重物品放到高处。\n\n"
     "提前规划转移路线和集合点，照看老人、儿童和行动不便人员。"),
    ("flood", "during", "洪涝中：远离积水与危险水域", "暴雨洪涝期间尽量减少外出，不涉水通过低洼路段。",
     "尽量留在安全的高处，关闭低楼层电源和燃气，防止积水倒灌。\n\n"
     "确需转移时避开下穿隧道、低洼路段、河道和山坡，不攀爬电线杆或围墙，不盲目涉水。\n\n"
     "驾车遇到积水应停车观察，积水较深时绕行；车辆熄火后及时撤离到高处。"),
    ("flood", "after", "洪涝后：清洁消毒与安全返家", "确认安全后再返家，注意饮水和用电安全。",
     "返家前确认房屋结构、供电和燃气安全，不进入受损或积水未退的建筑。\n\n"
     "不饮用被洪水污染的水源，接触污水后及时清洁消毒，食物和药品被浸泡后应丢弃。\n\n"
     "清理淤泥和垃圾时佩戴手套、胶鞋，配合社区开展环境消杀和灾情登记。"),
    ("typhoon", "pre", "台风前：加固门窗与储备物资", "关注台风路径，收回阳台物品并准备应急物资。",
     "关注台风预警和官方停课停工通知，关好门窗，必要时用胶带或防风板加固玻璃。\n\n"
     "收回阳台花盆、晾衣架等易坠物品，检查空调外机和广告牌固定情况。\n\n"
     "准备饮用水、食品、手电筒、充电宝和常用药品，提前给手机和移动电源充满电。"),
    ("typhoon", "during", "台风中：减少外出与远离迎风面", "台风期间留在室内，远离窗户和户外广告牌。",
     "尽量留在室内并远离迎风窗户，不在阳台停留，不使用燃气热水器或外出查看情况。\n\n"
     "如遇停电，使用手电筒照明，不使用明火；发现玻璃破碎或房屋进水，及时转移到安全房间。\n\n"
     "确需外出时避开树木、广告牌、围墙和积水路段，不靠近海边、河道和临时构建物。"),
    ("typhoon", "after", "台风后：排查隐患与有序恢复", "台风过后注意防范次生灾害，确认安全再外出。",
     "台风信号解除后不要立即前往海边、河道和山区，警惕山洪、滑坡和积水漏电风险。\n\n"
     "检查房屋门窗、电路和燃气设施，发现电线断落或燃气泄漏应远离并及时报警。\n\n"
     "清理倒伏树木和垃圾时注意防护，配合社区做好受灾登记和卫生防疫。"),
    ("landslide", "pre", "滑坡前：识别隐患与关注预警", "熟悉撤离路线，留意山坡裂缝和异常响动。",
     "居住在山区、陡坡和沟谷附近的居民，应关注地质灾害气象风险预警，熟悉向两侧高地撤离的路线。\n\n"
     "留意山坡出现裂缝、鼓包、树木倾斜、泉水变浑或房屋开裂等异常现象，发现后及时报告并做好撤离准备。\n\n"
     "不要在陡坡下、沟谷口和河道边建房或长时间停留。"),
    ("landslide", "during", "滑坡中：向两侧高地迅速撤离", "不要顺着滑坡方向跑，尽快远离沟谷和陡坡。",
     "发现滑坡或泥石流征兆时，立即向滑坡方向两侧的稳定高地撤离，不要顺沟谷向下游跑。\n\n"
     "来不及撤离时应抱住附近稳固的大树或躲在坚实障碍物后，保护头部，等待救援。\n\n"
     "撤离时远离房屋、电线杆和围墙，不返回危险区域取物品。"),
    ("landslide", "after", "滑坡后：警惕二次灾害与配合救援", "确认安全后再返回，注意山体松动和道路落石。",
     "滑坡停止后不要立即进入灾区，防止二次滑坡和泥石流；关注官方救援和道路管制信息。\n\n"
     "如有人员被埋压，及时报警并标明位置，不要盲目攀爬松动山体或使用大型工具挖掘。\n\n"
     "返回前检查房屋和道路安全，配合专业救援队伍开展排查和转移安置。"),
    ("lightning", "pre", "雷电前：关注预警与检查防雷设施", "雷雨来临前关好门窗，检查电器和防雷设施。",
     "关注雷电和强对流天气预警，提前关好门窗，收回阳台晾晒衣物和金属物品。\n\n"
     "检查家用电器接地和漏电保护装置，雷雨前拔掉不必要的电源插头，准备好手电筒和应急照明。\n\n"
     "户外活动应提前规划避险场所，避免在空旷高地、水边和孤立大树下停留。"),
    ("lightning", "during", "雷电中：远离空旷高地与金属物体", "尽快进入有防雷设施的建筑物，双脚并拢蹲下避险。",
     "在室内应关好门窗，尽量不使用有线电话和淋浴，远离金属窗框、水管和电器设备。\n\n"
     "在户外应尽快进入有防雷设施的建筑物或汽车内；附近没有建筑物时，双脚并拢蹲下，双手抱膝，尽量降低身体高度。\n\n"
     "不要在大树、电线杆、广告牌下避雨，不要在空旷地带奔跑或使用金属柄雨伞。"),
    ("lightning", "after", "雷电后：检查伤情与排除电气隐患", "雷雨过后检查电器和线路，正确救助受伤人员。",
     "雷雨停止后检查电器、线路和燃气设施，发现焦糊味、跳闸或电线损坏时先断电并联系专业人员。\n\n"
     "如有人遭雷击，应立即拨打急救电话，将伤者转移到安全处，必要时实施心肺复苏。\n\n"
     "关注后续强对流天气预警，避免立即返回空旷地带或水边活动。"),
    ("drought", "pre", "干旱前：科学储水与节水准备", "提前储备生活用水，检查储水容器和应急供水点。",
     "关注干旱预警和供水信息，提前准备干净的储水容器，储备满足基本生活的饮用水。\n\n"
     "检查家中水管、水龙头和马桶是否漏水，准备节水器具，了解社区应急供水点位置。\n\n"
     "农业和绿化用水尽量采用滴灌、喷灌等方式，避免大水漫灌和长时间放水。"),
    ("drought", "during", "干旱中：节约用水与保障饮水安全", "优先保障饮用水，循环利用生活用水。",
     "优先保障饮用水和基本生活用水，减少洗车、长时间淋浴和长流水洗碗等非必要用水。\n\n"
     "淘米水、洗菜水可收集用于浇花、冲厕；发现饮用水浑浊或有异味时停止饮用，联系供水部门或使用合格应急水源。\n\n"
     "关注官方供水预警和应急送水安排，不饮用来源不明的污水或积水。"),
    ("drought", "after", "干旱后：检查水源与恢复生产生活", "供水恢复后先排放管道存水，再逐步恢复正常用水。",
     "供水恢复后先排放管道内长期滞留的水，确认水质正常后再饮用和使用。\n\n"
     "检查水箱、水井和储水容器，及时清洗消毒，防止细菌滋生。\n\n"
     "农业生产恢复时优先修复灌溉设施，合理安排种植结构，配合有关部门做好旱情评估。"),
]

LEGACY_GUIDE_CONTENTS = {
    "检查家中悬挂物和柜体稳固情况，准备手电、饮用水、急救包，提前熟悉安全出口。",
    "在室内优先躲在坚固家具旁，在室外远离建筑物和电线杆，切勿乘坐电梯。",
    "检查人员伤情，关闭燃气和电源，按照统一指挥前往应急避难场所。",
    "关注气象和水文预警，低洼地区居民提前做好转移准备。",
}

SUPPLY_DEFS = {
    "earthquake": [
        ("应急手电筒", "1", "个", "选择续航稳定、便于携带的款式", True),
        ("饮用水", "3", "升/人", "按至少三天需求准备", True),
        ("急救包", "1", "套", "包含消毒、包扎用品和常用药品", True),
        ("重要证件复印件", "1", "份", "身份证、医保卡和紧急联系人信息", True),
        ("口哨", "1", "个", "被困时用于发出求救信号", False),
    ],
    "flood": [
        ("急救药品", "1", "套", "包含常用消毒、包扎和个人常用药", True),
        ("饮用水", "3", "升/人", "封装完好，存放在高处", True),
        ("防水袋", "1", "个", "存放证件、手机和重要文件", True),
        ("救生绳", "1", "根", "结实便携，用于转移时辅助固定", False),
    ],
    "typhoon": [
        ("手电筒与备用电池", "1", "套", "停电时使用，避免明火照明", True),
        ("门窗加固胶带", "1", "卷", "台风来临前加固玻璃和门窗", True),
        ("饮用水和方便食品", "3", "天量", "按家庭人口准备至少三天", True),
        ("急救药品", "1", "套", "包含常用药、消毒和包扎用品", True),
    ],
    "landslide": [
        ("应急背包", "1", "个", "轻便双肩包，便于快速撤离", True),
        ("防滑鞋", "1", "双", "山区撤离时防止滑倒", True),
        ("口哨与手电", "1", "套", "夜间撤离和求救使用", True),
        ("饮用水和急救包", "1", "套", "满足基本饮水与急救需求", True),
    ],
    "lightning": [
        ("手电筒", "1", "个", "强对流天气停电时使用", True),
        ("收音机", "1", "台", "接收广播预警信息", False),
        ("备用充电宝", "1", "个", "保持电量充足", True),
        ("急救药品", "1", "套", "准备常用药和急救用品", True),
    ],
    "drought": [
        ("食品级储水容器", "2", "个", "带盖、干净，避免阳光直射", True),
        ("瓶装饮用水", "3", "升/人", "优先保障饮用需求", True),
        ("净水片或滤水器", "1", "套", "应急情况下净化水源", False),
        ("防暑药品", "1", "套", "包含藿香正气、补液盐等", True),
    ],
}

CONTENT_DEFS = [
    {
        "title": "台风来临前的居家防风准备",
        "summary": "关注台风预警，加固门窗、收回阳台物品并准备应急物资。",
        "cover": "cover_typhoon_prep",
        "content_type": "article",
        "category": "escape",
        "disaster": "typhoon",
        "tags": ["台风", "居家", "防风"],
        "learning_minutes": 4,
        "body": "<h2>关注预警信息</h2><p>及时查看气象部门发布的台风路径和预警等级，关注社区停课、停工和转移通知。</p>"
                "<h2>加固门窗与阳台</h2><p>关好门窗，必要时用胶带或防风板加固玻璃；收回花盆、晾衣架等易坠物品，检查空调外机和遮阳棚。</p>"
                "<h2>准备应急物资</h2><p>备好饮用水、方便食品、手电筒、充电宝和常用药品，提前给手机充满电，并确认应急避难场所位置。</p>",
    },
    {
        "title": "台风期间出行与用电安全",
        "summary": "台风期间尽量减少外出，远离广告牌和积水路段，安全使用电器。",
        "cover": "cover_typhoon_travel",
        "content_type": "article",
        "category": "warning",
        "disaster": "typhoon",
        "tags": ["台风", "出行", "用电安全"],
        "learning_minutes": 3,
        "body": "<h2>减少外出</h2><p>台风影响期间尽量留在室内，远离迎风窗户；确需外出时避开广告牌、行道树、围墙和积水路段。</p>"
                "<h2>用电与用气</h2><p>如遇停电使用手电筒照明，不使用明火；发现房屋进水或线路受潮，及时切断电源并联系专业人员处理。</p>"
                "<h2>遇险求助</h2><p>发现人员被困或电线断落，保持安全距离并拨打应急电话求助。</p>",
    },
    {
        "title": "山区滑坡泥石流识别与撤离",
        "summary": "识别山坡裂缝、泉水变浑等征兆，发现险情立即向两侧高地撤离。",
        "cover": "cover_landslide_identify",
        "content_type": "article",
        "category": "escape",
        "disaster": "landslide",
        "tags": ["滑坡", "泥石流", "识别", "撤离"],
        "learning_minutes": 5,
        "body": "<h2>常见征兆</h2><p>留意山坡出现裂缝、鼓包，树木或电线杆倾斜，沟谷水位突然变化，泉水变浑以及房屋开裂等异常情况。</p>"
                "<h2>正确撤离方向</h2><p>发现滑坡或泥石流征兆时，立即向滑坡方向两侧的稳定高地撤离，不要顺着沟谷向下游跑。</p>"
                "<h2>及时报告</h2><p>撤离到安全区域后及时联系社区或拨打应急电话，标明险情位置，不要返回危险区域。</p>",
    },
    {
        "title": "暴雨后山区出行安全提示",
        "summary": "暴雨过后山区易发生滑坡和落石，出行应留意警示并避开危险路段。",
        "cover": "cover_landslide_rain",
        "content_type": "article",
        "category": "warning",
        "disaster": "landslide",
        "tags": ["山区", "暴雨", "出行安全"],
        "learning_minutes": 3,
        "body": "<h2>出行前查看预警</h2><p>关注地质灾害气象风险预警和道路管制信息，避免前往山区沟谷、陡坡和河道附近。</p>"
                "<h2>通过危险路段</h2><p>经过落石和塌方路段时保持车速平稳，留意警示标志，不在陡坡下停车停留。</p>"
                "<h2>遇险处置</h2><p>发现山体落石或道路开裂，立即停车撤离到安全地带并及时报警。</p>",
    },
    {
        "title": "雷雨天气室内外防雷要点",
        "summary": "雷雨来临时尽快进入有防雷设施的建筑物，远离空旷高地和水边。",
        "cover": "cover_lightning_safety",
        "content_type": "article",
        "category": "escape",
        "disaster": "lightning",
        "tags": ["雷电", "防雷", "户外安全"],
        "learning_minutes": 4,
        "body": "<h2>户外避险</h2><p>雷雨天气避免在空旷高地、水边、大树和广告牌下停留，尽快进入有防雷设施的建筑物或汽车内。</p>"
                "<h2>无建筑物时</h2><p>附近没有掩蔽场所时，双脚并拢蹲下，双手抱膝，尽量降低身体高度，不要奔跑或使用金属柄雨伞。</p>"
                "<h2>室内防护</h2><p>关好门窗，尽量不使用有线电话和淋浴，拔掉不必要的电器插头，远离金属窗框和水管。</p>",
    },
    {
        "title": "居家防雷安全检查清单",
        "summary": "检查接地、漏电保护和电器线路，雷雨前做好居家防雷准备。",
        "cover": "cover_lightning_home",
        "content_type": "article",
        "category": "basics",
        "disaster": "lightning",
        "tags": ["雷电", "居家", "安全检查"],
        "learning_minutes": 3,
        "body": "<h2>检查线路与接地</h2><p>定期检查家用电器接地、漏电保护器和插座线路，发现老化破损及时更换。</p>"
                "<h2>雷雨前准备</h2><p>关好门窗，收回阳台金属物品，准备手电筒等应急照明，雷雨时尽量减少使用有线电器。</p>"
                "<h2>异常处置</h2><p>发现电器焦糊、跳闸或雷击损坏，先切断电源并联系专业人员检修。</p>",
    },
    {
        "title": "干旱时期家庭节水与储水方法",
        "summary": "优先保障饮用水，科学储水并循环利用生活用水。",
        "cover": "cover_drought_water",
        "content_type": "article",
        "category": "supply",
        "disaster": "drought",
        "tags": ["干旱", "节水", "储水"],
        "learning_minutes": 4,
        "body": "<h2>科学储水</h2><p>使用干净的食品级储水容器，储水容器加盖并放在阴凉处，按家庭人口储备基本饮用水。</p>"
                "<h2>节约用水</h2><p>缩短淋浴时间，及时维修漏水龙头；淘米水、洗菜水可收集用于浇花和冲厕。</p>"
                "<h2>饮水安全</h2><p>不饮用来源不明的水；发现自来水浑浊或有异味时，停止饮用并联系供水部门。</p>",
    },
    {
        "title": "干旱期间生活与农业用水安排",
        "summary": "了解应急供水安排，合理安排生活与农业用水，减少浪费。",
        "cover": "cover_drought_crops",
        "content_type": "article",
        "category": "basics",
        "disaster": "drought",
        "tags": ["干旱", "应急供水", "农业节水"],
        "learning_minutes": 3,
        "body": "<h2>关注供水信息</h2><p>及时了解官方旱情预警、限时供水和应急送水安排，提前做好储水准备。</p>"
                "<h2>合理安排用水</h2><p>优先保障生活饮用水，农业灌溉采用滴灌、喷灌等节水方式，避免大水漫灌。</p>"
                "<h2>互助与报告</h2><p>发现供水管道破损或用水困难，及时向社区和供水部门反映。</p>",
    },
    {
        "title": "社区暴雨内涝应急排涝案例",
        "summary": "社区通过提前布防、及时排涝和居民互助，有效应对暴雨内涝。",
        "cover": "cover_case_flood_drain",
        "content_type": "case",
        "category": "case",
        "disaster": "flood",
        "tags": ["洪涝", "内涝", "社区", "排涝"],
        "learning_minutes": 4,
        "body": "<p>某社区在收到暴雨预警后，提前清理排水口、在地下车库入口设置挡水板，并通过居民群发布避险提示。</p>"
                "<p>暴雨期间社区应急队伍分片巡查低洼路段，及时设置警示标志，协助行动不便居民转移到高处。</p>"
                "<p>积水退去后，社区组织检查配电设施和环境卫生，复盘排涝薄弱点位并完善应急预案。</p>",
    },
    {
        "title": "沿海社区台风转移安置案例",
        "summary": "台风来临前有序组织沿海居民转移，做好安置点服务保障。",
        "cover": "cover_case_typhoon_evac",
        "content_type": "case",
        "category": "case",
        "disaster": "typhoon",
        "tags": ["台风", "转移安置", "社区"],
        "learning_minutes": 4,
        "body": "<p>台风预警发布后，沿海社区按照预案逐户通知低洼区域和临时工棚人员转移，重点登记老人、儿童和行动不便居民。</p>"
                "<p>安置点提前准备饮用水、食品、照明和医疗物资，安排志愿者维持秩序并做好人员登记。</p>"
                "<p>台风过境后，社区分批组织居民返家，检查房屋和用电安全，避免次生事故发生。</p>",
    },
    {
        "title": "山区村寨滑坡预警撤离案例",
        "summary": "监测员发现山坡裂缝后及时预警，村寨居民按路线安全撤离。",
        "cover": "cover_case_landslide_evac",
        "content_type": "case",
        "category": "case",
        "disaster": "landslide",
        "tags": ["滑坡", "预警", "撤离", "村寨"],
        "learning_minutes": 4,
        "body": "<p>连续强降雨期间，地质灾害监测员巡查时发现村后山坡出现新裂缝并伴有小范围掉石，立即上报并鸣哨预警。</p>"
                "<p>村干部按照预案组织居民向两侧高地撤离，避免顺沟谷转移，并逐户确认人员情况。</p>"
                "<p>滑坡发生后，现场设置警戒线，专业队伍开展排查评估，确认安全后才组织居民有序返回。</p>",
    },
    {
        "title": "学校雷电天气应急避险案例",
        "summary": "学校在雷雨天气及时调整户外活动，组织师生进入安全场所避险。",
        "cover": "cover_case_lightning_school",
        "content_type": "case",
        "category": "case",
        "disaster": "lightning",
        "tags": ["雷电", "学校", "应急避险"],
        "learning_minutes": 3,
        "body": "<p>雷雨云团临近时，学校根据预警及时停止体育课和户外活动，组织学生有序返回教室。</p>"
                "<p>教师提醒学生关好门窗，远离金属窗框和电器设备，不使用有线电话等设备。</p>"
                "<p>雷雨结束后，学校检查操场设施和配电线路，并通过主题班会复习防雷知识。</p>",
    },
    {
        "title": "旱情期间应急供水保障案例",
        "summary": "多部门联动设置应急供水点，保障居民基本生活用水。",
        "cover": "cover_case_drought_supply",
        "content_type": "case",
        "category": "case",
        "disaster": "drought",
        "tags": ["干旱", "应急供水", "民生保障"],
        "learning_minutes": 3,
        "body": "<p>持续干旱导致部分地区供水紧张，相关部门及时启用应急备用水源，并在社区设置临时供水点。</p>"
                "<p>社区通过公告和网格群发布送水时间，优先保障老人、儿童和困难家庭的基本生活用水。</p>"
                "<p>同时开展节水宣传，引导居民循环利用生活用水，减少非必要用水。</p>",
    },
]

NEWS_DEFS = [
    {
        "title": "应急避难场所开放信息更新公告",
        "summary": "近期已完成多个应急避难场所信息维护，公众可在线查询位置、开放时间和设施情况。",
        "cover": "cover_news_shelter",
        "category": "notice",
        "is_top": False,
        "sort_order": 2,
        "body": "<p>为进一步方便公众查询身边避难场所，近期对应急避难场所的位置、容量、开放时间和应急设施信息进行了更新维护。</p>"
                "<p>公众可通过 H5 端「避难场所」栏目查看场所详情、距离和路线提示，遇到灾害预警时请服从现场工作人员引导。</p>",
    },
    {
        "title": "冬季家庭取暖与用电安全提示",
        "summary": "冬季气温下降，取暖设备使用增多，请注意用电、用气和消防安全。",
        "cover": "cover_news_winter",
        "category": "news",
        "is_top": False,
        "sort_order": 3,
        "body": "<p>冬季使用电暖器、空调和电热毯时，应选择合格产品，不私拉乱接电线，不长时间超负荷用电。</p>"
                "<p>使用燃气热水器和煤炉时保持室内通风，安装一氧化碳报警器，离家前关闭电源和燃气阀门。</p>"
                "<p>遇到火情及时拨打火警电话，沿安全通道有序撤离，不乘坐电梯。</p>",
    },
    {
        "title": "防灾减灾线上答题活动获奖名单公布",
        "summary": "本期线上答题活动圆满结束，感谢广大市民积极参与。",
        "cover": "cover_news_quiz",
        "category": "activity",
        "is_top": False,
        "sort_order": 4,
        "body": "<p>本期防灾减灾知识线上答题活动已顺利结束，众多市民通过答题学习了地震、洪涝、台风等灾害避险知识。</p>"
                "<p>获奖用户可登录公众端查看答题记录与个人中心信息，后续还将推出更多主题答题活动，欢迎持续关注。</p>",
    },
]

COLUMN_DEFS = [
    {
        "code": "earthquake_escape_2026",
        "name": "地震避险专题",
        "description": "地震应急准备、震时避险与震后处置知识合集。",
        "cover": "cover_earthquake_safety",
        "link_url": "#/contents?disaster_id=1",
        "sort_order": 2,
    },
    {
        "code": "flood_prevention_2026",
        "name": "防汛避险专题",
        "description": "暴雨洪涝预警、出行安全与家庭防范指南。",
        "cover": "cover_flood_prep",
        "link_url": "#/contents?disaster_id=2",
        "sort_order": 3,
    },
    {
        "code": "emergency_supplies_2026",
        "name": "家庭应急物资清单",
        "description": "按灾种整理的家庭应急物资储备建议。",
        "cover": "cover_earthquake_safety",
        "link_url": "#/supplies",
        "sort_order": 4,
    },
]

DICT_DEFS = [
    ("disaster_type", "自然灾害类型", "自然灾害分类及编码", [
        ("地震", "earthquake"), ("洪涝", "flood"), ("台风", "typhoon"),
        ("滑坡泥石流", "landslide"), ("雷电", "lightning"), ("干旱", "drought"),
    ]),
    ("content_type", "科普内容类型", "科普内容类型枚举", [
        ("科普文章", "article"), ("典型案例", "case"), ("避险指南", "guide"), ("科普视频", "video"),
    ]),
    ("content_status", "内容状态", "科普内容审核发布状态", [
        ("草稿", "draft"), ("待审核", "pending_review"), ("已发布", "published"),
        ("已驳回", "rejected"), ("已下架", "offline"),
    ]),
    ("guide_stage", "指南阶段", "避险指南适用灾害阶段", [
        ("灾前预防", "pre"), ("灾中避险", "during"), ("灾后处置", "after"),
    ]),
    ("question_type", "题目类型", "题库题型枚举", [
        ("单选题", "single"), ("多选题", "multiple"), ("判断题", "judge"),
    ]),
    ("question_difficulty", "题目难度", "题库难度枚举", [
        ("简单", "easy"), ("中等", "medium"), ("困难", "hard"),
    ]),
    ("feedback_type", "反馈类型", "公众意见反馈类型", [
        ("建议", "suggestion"), ("问题反馈", "bug"), ("内容纠错", "content"), ("其他", "other"),
    ]),
    ("feedback_status", "反馈处理状态", "意见反馈处理流程状态", [
        ("待处理", "pending"), ("处理中", "processing"), ("已解决", "resolved"), ("已关闭", "closed"),
    ]),
    ("place_operation_status", "场所开放状态", "避难场所开放运营状态", [
        ("开放", "open"), ("已关闭", "closed"), ("满员", "full"),
    ]),
    ("news_category", "资讯分类", "资讯公告分类编码", [
        ("通知公告", "notice"), ("科普动态", "news"), ("活动资讯", "activity"),
    ]),
    ("place_level", "场所级别", "避难场所行政级别", [
        ("市级", "city"), ("区级", "district"), ("街道级", "street"), ("社区级", "community"),
    ]),
]

POINT_RULE_DEFS = [
    ("learning_complete", "学习科普内容", "learning.complete", 5, "完成一篇科普内容学习"),
    ("quiz_passed", "答题活动通过", "quiz.passed", 10, "答题成绩达到活动合格线"),
    ("quiz_full_score", "答题活动满分", "quiz.full_score", 20, "答题活动获得满分"),
    ("feedback_adopted", "反馈被采纳", "feedback.adopted", 10, "提交的意见反馈被采纳"),
    ("activity_checkin", "参加线下活动", "activity.checkin", 5, "参与线下科普宣传活动"),
    ("daily_login", "每日登录", "user.login", 1, "每日首次登录公众端"),
]

BADGE_DEFS = [
    ("learning_pioneer", "学习先锋", "累计完成 10 篇科普内容学习", "icon_badge_learning"),
    ("quiz_master", "答题达人", "在答题活动中取得 90 分以上成绩", "icon_badge_quiz"),
    ("safety_guardian", "安全守护者", "完成学习与答题并提交有效反馈", "icon_badge_guardian"),
]

QUESTION_BANK = [
    {
        "disaster": "earthquake", "type": "single", "difficulty": "easy",
        "stem": "地震发生时，在室内应优先采取哪项措施？",
        "options": ["立即乘坐电梯下楼", "躲在坚固家具旁并护住头部", "站在窗边观察情况", "点燃蜡烛照明"],
        "answer": [2],
        "analysis": "室内避震应就近躲在坚固家具旁或承重墙墙角，护住头颈，远离窗户和坠落物。",
    },
    {
        "disaster": "flood", "type": "multiple", "difficulty": "medium",
        "stem": "洪涝来临前，家庭应急准备应包括哪些物品？",
        "options": ["饮用水和方便食品", "手电筒和充电设备", "常用急救药品", "大量易燃物品"],
        "answer": [1, 2, 3],
        "analysis": "应准备饮用水、食品、照明、通信和急救物资，不应存放不必要且危险的易燃物。",
    },
    {
        "disaster": "typhoon", "type": "judge", "difficulty": "easy",
        "stem": "台风预警期间，应尽量减少外出并加固门窗。",
        "options": ["正确", "错误"],
        "answer": [1],
        "analysis": "台风期间应减少外出，关好门窗，及时收回或加固阳台易坠物品。",
    },
    {
        "disaster": "earthquake", "type": "multiple", "difficulty": "medium",
        "stem": "地震发生后，室内人员撤离时应注意哪些事项？",
        "options": ["不乘坐电梯", "沿安全通道有序撤离", "返回室内取贵重物品", "注意避开坠落物"],
        "answer": [1, 2, 4],
        "analysis": "震后撤离应走安全通道，不乘电梯、不返回取物，并注意避开坠落物和受损建筑。",
    },
    {
        "disaster": "earthquake", "type": "single", "difficulty": "easy",
        "stem": "在室外遇到地震时，以下做法正确的是？",
        "options": ["靠近建筑物躲避", "跑到开阔地带并远离电线杆和广告牌", "站在天桥上", "躲进汽车内"],
        "answer": [2],
        "analysis": "室外遇震应迅速前往开阔地带，远离建筑物、电线杆、广告牌和围墙。",
    },
    {
        "disaster": "earthquake", "type": "judge", "difficulty": "easy",
        "stem": "地震发生后，应优先关闭燃气阀门和电源，防止次生灾害。",
        "options": ["正确", "错误"],
        "answer": [1],
        "analysis": "震后如条件允许应及时关闭燃气阀门和电源总闸，防止火灾等次生灾害。",
    },
    {
        "disaster": "flood", "type": "single", "difficulty": "easy",
        "stem": "暴雨天驾车遇到积水路段，正确做法是？",
        "options": ["加速冲过", "停车观察，积水较深时绕行", "跟随前车强行通过", "熄火后再次启动"],
        "answer": [2],
        "analysis": "遇到积水路段应先停车观察水深，积水较深应绕行，不盲目涉水通过。",
    },
    {
        "disaster": "flood", "type": "multiple", "difficulty": "medium",
        "stem": "洪涝转移时，应尽量携带哪些物品？",
        "options": ["饮用水和常用药品", "身份证件", "手电筒和充电宝", "大件家具"],
        "answer": [1, 2, 3],
        "analysis": "转移时应携带饮用水、药品、证件和照明通信设备，大件家具不宜携带。",
    },
    {
        "disaster": "flood", "type": "judge", "difficulty": "medium",
        "stem": "发现有人溺水时，不熟悉水性的人员应立即下水施救。",
        "options": ["正确", "错误"],
        "answer": [2],
        "analysis": "不熟悉水性的人员不应盲目下水施救，应呼喊求助、拨打救援电话并利用救生器材施救。",
    },
    {
        "disaster": "typhoon", "type": "single", "difficulty": "easy",
        "stem": "台风来临前，阳台上的花盆等物品应如何处理？",
        "options": ["摆放在窗台", "及时收回室内或加固", "推到阳台边缘", "不用处理"],
        "answer": [2],
        "analysis": "台风前应收回收紧阳台花盆、晾衣架等易坠物品，防止高空坠物伤人。",
    },
    {
        "disaster": "typhoon", "type": "multiple", "difficulty": "easy",
        "stem": "台风期间居家防范措施包括哪些？",
        "options": ["关紧门窗", "远离迎风窗户", "准备应急照明和饮用水", "外出拍摄台风"],
        "answer": [1, 2, 3],
        "analysis": "台风期间应关紧门窗、远离迎风窗户并准备应急物资，避免外出。",
    },
    {
        "disaster": "typhoon", "type": "judge", "difficulty": "easy",
        "stem": "台风橙色预警期间，应尽量避免外出并关注官方停工停课通知。",
        "options": ["正确", "错误"],
        "answer": [1],
        "analysis": "台风橙色预警期间应减少外出，及时关注官方停课停工和转移通知。",
    },
    {
        "disaster": "landslide", "type": "single", "difficulty": "easy",
        "stem": "山区遇到暴雨，发现山坡出现裂缝并伴有异响时，应？",
        "options": ["继续停留观察", "立即向两侧稳定高地撤离", "顺着沟谷向下跑", "躲到陡坡下方"],
        "answer": [2],
        "analysis": "发现滑坡征兆应立即向滑坡方向两侧的稳定高地撤离，不能顺沟谷向下跑。",
    },
    {
        "disaster": "landslide", "type": "multiple", "difficulty": "medium",
        "stem": "滑坡泥石流来临前可能出现哪些征兆？",
        "options": ["山坡裂缝或鼓包", "沟谷水位突然变化", "树木倾斜、房屋开裂", "天气持续晴朗"],
        "answer": [1, 2, 3],
        "analysis": "山坡裂缝、沟谷水位突变、树木倾斜和房屋开裂都可能是滑坡泥石流征兆。",
    },
    {
        "disaster": "landslide", "type": "judge", "difficulty": "easy",
        "stem": "滑坡发生时，应向滑坡滑动方向的两侧逃离，不要顺着滑坡方向跑。",
        "options": ["正确", "错误"],
        "answer": [1],
        "analysis": "向两侧稳定高地撤离可尽快脱离滑坡影响范围，顺滑坡方向跑十分危险。",
    },
    {
        "disaster": "landslide", "type": "single", "difficulty": "medium",
        "stem": "暴雨过后经过山区公路，以下做法正确的是？",
        "options": ["在陡坡下停车休息", "快速通过可能落石路段并留意警示", "靠近河道行走", "攀爬松动山体拍照"],
        "answer": [2],
        "analysis": "暴雨后山区易发生落石和滑坡，通过时应留意警示、保持车速平稳，不在陡坡下停留。",
    },
    {
        "disaster": "lightning", "type": "single", "difficulty": "easy",
        "stem": "雷雨天气在户外，正确的避险方式是？",
        "options": ["躲在大树下", "尽快进入有防雷设施的建筑物", "站在空旷高地", "在水边钓鱼"],
        "answer": [2],
        "analysis": "雷雨天气应尽快进入有防雷设施的建筑物或汽车内，远离大树、水边和空旷高地。",
    },
    {
        "disaster": "lightning", "type": "multiple", "difficulty": "medium",
        "stem": "雷电天气室内应注意哪些事项？",
        "options": ["关好门窗", "尽量不使用有线电话和洗澡", "拔掉不必要的电器插头", "靠近金属窗框"],
        "answer": [1, 2, 3],
        "analysis": "雷电天气应关好门窗，减少使用有线电话和淋浴，拔掉不必要电器插头，远离金属窗框。",
    },
    {
        "disaster": "lightning", "type": "judge", "difficulty": "easy",
        "stem": "雷雨天气可以在空旷地带的孤立大树下避雨。",
        "options": ["正确", "错误"],
        "answer": [2],
        "analysis": "孤立大树容易引雷，雷雨天气不应在大树下避雨。",
    },
    {
        "disaster": "lightning", "type": "single", "difficulty": "medium",
        "stem": "在户外遇到雷电且附近没有建筑物时，应采取什么姿势？",
        "options": ["站立不动", "双脚并拢蹲下，双手抱膝，尽量降低身体高度", "平躺在地面", "快速奔跑"],
        "answer": [2],
        "analysis": "附近无建筑物时应双脚并拢蹲下、双手抱膝，尽量降低身体高度，减少跨步电压伤害。",
    },
    {
        "disaster": "drought", "type": "single", "difficulty": "easy",
        "stem": "干旱期间家庭节水，以下做法最合理的是？",
        "options": ["长流水洗碗", "收集雨水和淘米水用于浇花、冲厕", "每天多次洗车", "长时间开着水龙头"],
        "answer": [2],
        "analysis": "收集雨水和淘米水用于浇花、冲厕可以提高水的重复利用率。",
    },
    {
        "disaster": "drought", "type": "multiple", "difficulty": "easy",
        "stem": "干旱时期家庭应提前做哪些储水准备？",
        "options": ["准备干净储水容器", "储备瓶装饮用水", "了解应急供水点", "随意存放污水"],
        "answer": [1, 2, 3],
        "analysis": "应准备干净储水容器和饮用水，了解应急供水点，不能随意存放污水影响卫生。",
    },
    {
        "disaster": "drought", "type": "judge", "difficulty": "easy",
        "stem": "持续干旱期间，应关注官方供水预警，避免过量储水造成浪费。",
        "options": ["正确", "错误"],
        "answer": [1],
        "analysis": "干旱期间应关注官方供水预警并合理储水，避免盲目囤水造成浪费和水质变差。",
    },
    {
        "disaster": "drought", "type": "single", "difficulty": "medium",
        "stem": "干旱预警期间，发现饮用水浑浊或有异味时应？",
        "options": ["直接饮用", "停止饮用并联系供水部门或使用合格应急水源", "煮沸即可放心饮用", "加入香精"],
        "answer": [2],
        "analysis": "饮用水出现浑浊或异味应停止饮用，及时联系供水部门或使用合格的应急水源。",
    },
]

EXAM_1_STEMS = [
    "地震发生时，在室内应优先采取哪项措施？",
    "洪涝来临前，家庭应急准备应包括哪些物品？",
    "台风预警期间，应尽量减少外出并加固门窗。",
    "地震发生后，室内人员撤离时应注意哪些事项？",
    "暴雨天驾车遇到积水路段，正确做法是？",
    "台风期间居家防范措施包括哪些？",
    "山区遇到暴雨，发现山坡出现裂缝并伴有异响时，应？",
    "雷雨天气在户外，正确的避险方式是？",
    "干旱期间家庭节水，以下做法最合理的是？",
    "滑坡发生时，应向滑坡滑动方向的两侧逃离，不要顺着滑坡方向跑。",
]

EXAM_2_STEMS = [
    "地震发生后，应优先关闭燃气阀门和电源，防止次生灾害。",
    "在室外遇到地震时，以下做法正确的是？",
    "洪涝转移时，应尽量携带哪些物品？",
    "发现有人溺水时，不熟悉水性的人员应立即下水施救。",
    "台风来临前，阳台上的花盆等物品应如何处理？",
    "台风橙色预警期间，应尽量避免外出并关注官方停工停课通知。",
    "雷电天气室内应注意哪些事项？",
    "在户外遇到雷电且附近没有建筑物时，应采取什么姿势？",
    "干旱时期家庭应提前做哪些储水准备？",
    "持续干旱期间，应关注官方供水预警，避免过量储水造成浪费。",
]


def _ensure_config(db: Session, key: str, value, description: str) -> SystemConfig:
    row = db.query(SystemConfig).filter(SystemConfig.key == key).first()
    if row is None:
        row = SystemConfig(key=key, value=value, description=description)
        db.add(row)
    return row


def _ensure_file_records(db: Session, admin: User) -> None:
    for slug, (scene, ext) in SEED_ASSETS.items():
        file_id = str(uuid5(NAMESPACE_URL, f"natdis/seed/{scene}/{slug}"))
        if db.get(FileRecord, file_id) is not None:
            continue
        abs_path = settings.data_dir / "civic" / scene / f"{file_id}.{ext}"
        if not abs_path.exists():
            continue
        raw = abs_path.read_bytes()
        db.add(
            FileRecord(
                id=file_id,
                uploader_id=admin.id,
                scene=scene,
                original_name=f"{slug}.{ext}",
                stored_name=f"{file_id}.{ext}",
                relative_path=f"civic/{scene}/{file_id}.{ext}",
                url=seed_asset_url(slug),
                mime_type="image/png" if ext == "png" else "image/jpeg",
                size=len(raw),
                sha256=hashlib.sha256(raw).hexdigest(),
                status="ready",
            )
        )


def seed_foundation_data(db: Session, admin: User, disaster_map: Dict[str, Disaster]) -> None:
    """幂等补齐灾种图标、内容、指南、物资、场所、资讯、题库、字典与配置等基础数据。"""
    now = utcnow()
    category_map = {item.code: item for item in db.query(Category).all()}
    place_category_map = {item.code: item for item in db.query(PlaceCategory).all()}

    # 灾种图标
    legacy_earthquake_icon = "/files/civic/other/09c0fc5d-c7dd-4e8a-9691-b4ece6f42623.png"
    for code, disaster in disaster_map.items():
        target = seed_asset_url(f"icon_{code}")
        if not disaster.icon_url or disaster.icon_url == legacy_earthquake_icon:
            disaster.icon_url = target

    # 场所分类补充容量与级别默认值
    category_defaults = {
        "emergency_shelter": (10000, "区级"),
        "indoor": (2000, "街道级"),
        "outdoor": (6000, "区级"),
    }
    for code, (capacity, level) in category_defaults.items():
        item = place_category_map.get(code)
        if item and not item.capacity and not item.level:
            item.capacity = capacity
            item.level = level

    # 种子内容封面
    seed_cover_map = {
        "地震发生时如何科学避险": "cover_earthquake_safety",
        "暴雨洪涝来临前的家庭准备清单": "cover_flood_prep",
        "社区地震应急疏散演练案例": "cover_case_earthquake_drill",
    }
    for title, slug in seed_cover_map.items():
        row = db.query(Content).filter(Content.title == title).first()
        if row and not row.cover_url:
            row.cover_url = seed_asset_url(slug)

    # 新增文章与案例
    for item in CONTENT_DEFS:
        if db.query(Content).filter(Content.title == item["title"]).first() is not None:
            continue
        db.add(
            Content(
                title=item["title"],
                summary=item["summary"],
                body=item["body"],
                cover_url=seed_asset_url(item["cover"]),
                content_type=item["content_type"],
                disaster_id=disaster_map[item["disaster"]].id,
                category_id=category_map[item["category"]].id,
                status="published",
                author_id=admin.id,
                reviewer_id=admin.id,
                review_comment="内容完整，审核通过",
                tags=item["tags"],
                learning_minutes=item["learning_minutes"],
                published_at=now,
            )
        )

    # 避险指南：每个灾种补齐灾前/灾中/灾后
    for disaster_code, stage, title, summary, content in GUIDE_DEFS:
        did = disaster_map[disaster_code].id
        row = db.query(Guide).filter(Guide.disaster_id == did, Guide.stage == stage).first()
        if row is None:
            db.add(
                Guide(
                    disaster_id=did,
                    title=title,
                    stage=stage,
                    summary=summary,
                    content=content,
                    status="published",
                    sort_order={"pre": 1, "during": 2, "after": 3}[stage],
                )
            )
        elif row.content in LEGACY_GUIDE_CONTENTS or not row.content:
            row.title = title
            row.summary = summary
            row.content = content
            row.status = "published"

    # 应急物资
    for disaster_code, items in SUPPLY_DEFS.items():
        did = disaster_map[disaster_code].id
        for index, (name, quantity, unit, note, required) in enumerate(items, start=1):
            target_sort = did * 10 + index
            exists = (
                db.query(Supply)
                .filter(Supply.disaster_id == did, Supply.name == name)
                .first()
            )
            if exists:
                if exists.sort_order != target_sort:
                    exists.sort_order = target_sort
                continue
            db.add(
                Supply(
                    disaster_id=did,
                    name=name,
                    quantity=quantity,
                    unit=unit,
                    note=note,
                    required=required,
                    sort_order=target_sort,
                )
            )

    # 轮播图与线下活动封面
    banner = db.query(Banner).filter(Banner.title == "全国防灾减灾日科普专题").first()
    if banner:
        if not banner.image_url:
            banner.image_url = seed_asset_url("banner_national_day")
        if not banner.link_url:
            banner.link_url = "#/guides"
    activity = db.query(Activity).filter(Activity.title == "防灾减灾知识线上答题活动").first()
    if activity and not activity.cover_url:
        activity.cover_url = seed_asset_url("cover_activity_quiz_online")

    # 资讯公告
    for index, item in enumerate(NEWS_DEFS, start=1):
        if db.query(News).filter(News.title == item["title"]).first() is not None:
            continue
        db.add(
            News(
                title=item["title"],
                summary=item["summary"],
                content=item["body"],
                cover_url=seed_asset_url(item["cover"]),
                category=item["category"],
                status="published",
                is_top=item["is_top"],
                sort_order=item["sort_order"],
                author_id=admin.id,
                published_at=now - timedelta(days=index),
            )
        )

    # 宣传栏目
    for item in COLUMN_DEFS:
        if db.query(PromoColumn).filter(PromoColumn.code == item["code"]).first() is not None:
            continue
        db.add(
            PromoColumn(
                code=item["code"],
                name=item["name"],
                description=item["description"],
                cover_url=seed_asset_url(item["cover"]),
                link_url=item["link_url"],
                sort_order=item["sort_order"],
                status="enabled",
            )
        )

    # 避难场所：补全既有场所信息并补充室内/室外类型
    place_updates = [
        ("朝阳区应急避难场所", "earthquake", ["place_chaoyang_1", "place_chaoyang_2"]),
        ("海淀公园应急避难场所", "earthquake", ["place_haidian_1", "place_haidian_2"]),
    ]
    for name, disaster_code, image_slugs in place_updates:
        row = db.query(Place).filter(Place.name == name).first()
        if row:
            if not row.disaster_id:
                row.disaster_id = disaster_map[disaster_code].id
            if not row.images:
                row.images = [seed_asset_url(slug) for slug in image_slugs]

    new_places = [
        {
            "name": "望京体育中心室内避险点",
            "address": "北京市朝阳区望京北路 39 号",
            "longitude": 116.4705,
            "latitude": 39.9962,
            "category": "indoor",
            "disaster": "typhoon",
            "capacity": 1200,
            "level": "街道级",
            "contact_phone": "010-64700001",
            "open_hours": "预警期间 24 小时开放",
            "description": "室内应急避险场所，配备应急供电、医疗点和母婴休息区。",
            "facilities": ["室内避险区", "应急供电", "医疗点", "母婴休息区", "无障碍通道"],
            "cover": ["place_wangjing_1", "place_wangjing_2"],
        },
        {
            "name": "奥林匹克森林公园室外避险点",
            "address": "北京市朝阳区科荟路 33 号",
            "longitude": 116.3925,
            "latitude": 40.0165,
            "category": "outdoor",
            "disaster": "flood",
            "capacity": 3000,
            "level": "区级",
            "contact_phone": "010-64500002",
            "open_hours": "24 小时",
            "description": "地势较高的室外应急避险场所，可提供应急棚宿、供水和物资保障。",
            "facilities": ["应急棚宿区", "物资储备", "应急供水", "广播系统", "无障碍通道"],
            "cover": ["place_olympic_1", "place_olympic_2"],
        },
    ]
    for item in new_places:
        if db.query(Place).filter(Place.name == item["name"]).first() is not None:
            continue
        db.add(
            Place(
                name=item["name"],
                address=item["address"],
                longitude=item["longitude"],
                latitude=item["latitude"],
                category_id=place_category_map[item["category"]].id,
                disaster_id=disaster_map[item["disaster"]].id,
                capacity=item["capacity"],
                level=item["level"],
                contact_phone=item["contact_phone"],
                open_hours=item["open_hours"],
                description=item["description"],
                facilities=item["facilities"],
                images=[seed_asset_url(slug) for slug in item["cover"]],
                status="published",
                operation_status="open",
                created_by=admin.id,
            )
        )

    # 题库
    question_by_stem: Dict[str, Question] = {
        q.stem: q for q in db.query(Question).all()
    }
    for item in QUESTION_BANK:
        existing = question_by_stem.get(item["stem"])
        if existing is None:
            row = Question(
                disaster_id=disaster_map[item["disaster"]].id,
                question_type=item["type"],
                stem=item["stem"],
                options=[{"id": idx + 1, "text": text} for idx, text in enumerate(item["options"])],
                answer=item["answer"],
                analysis=item["analysis"],
                difficulty=item["difficulty"],
                score=10,
                enabled=True,
            )
            db.add(row)
            db.flush()
            question_by_stem[item["stem"]] = row
        elif existing.score == 20:
            existing.score = 10
    db.flush()

    exam_1 = db.query(Exam).filter(Exam.title == "防灾减灾基础知识测验").first()
    exam_1_ids = [question_by_stem[stem].id for stem in EXAM_1_STEMS if stem in question_by_stem]
    if exam_1 is None:
        exam_1 = Exam(
            title="防灾减灾基础知识测验",
            description="覆盖地震、洪涝、台风、滑坡泥石流、雷电、干旱六类灾害的 10 道基础题。",
            question_ids=exam_1_ids,
            pass_score=60,
            duration_minutes=10,
        )
        db.add(exam_1)
        db.flush()
    else:
        exam_1.description = "覆盖地震、洪涝、台风、滑坡泥石流、雷电、干旱六类灾害的 10 道基础题。"
        exam_1.question_ids = exam_1_ids
        exam_1.pass_score = 60
        exam_1.duration_minutes = 10

    activity_1 = db.query(QuizActivity).filter(QuizActivity.title == "防灾减灾知识线上答题活动").first()
    if activity_1 is None:
        activity_1 = QuizActivity(
            exam_id=exam_1.id,
            title="防灾减灾知识线上答题活动",
            description="完成答题，检验防灾避险知识掌握情况。",
            cover_url=seed_asset_url("cover_quiz_winter_1"),
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=60),
            max_attempts=3,
            pass_score=60,
            status="published",
        )
        db.add(activity_1)
        db.flush()
    else:
        if not activity_1.cover_url:
            activity_1.cover_url = seed_asset_url("cover_quiz_winter_1")
        activity_1.pass_score = 60

    exam_2_ids = [question_by_stem[stem].id for stem in EXAM_2_STEMS if stem in question_by_stem]
    exam_2 = db.query(Exam).filter(Exam.title == "自然灾害综合避险测验").first()
    if exam_2 is None:
        exam_2 = Exam(
            title="自然灾害综合避险测验",
            description="综合考查地震、洪涝、台风、滑坡泥石流、雷电和干旱场景下的避险自救能力。",
            question_ids=exam_2_ids,
            pass_score=60,
            duration_minutes=10,
        )
        db.add(exam_2)
        db.flush()
    activity_2 = db.query(QuizActivity).filter(QuizActivity.title == "冬季防灾减灾知识挑战赛").first()
    if activity_2 is None:
        activity_2 = QuizActivity(
            exam_id=exam_2.id,
            title="冬季防灾减灾知识挑战赛",
            description="综合避险知识挑战，每题 10 分，满分 100 分，达到 60 分即可通过。",
            cover_url=seed_asset_url("cover_quiz_winter_2"),
            start_at=now - timedelta(days=1),
            end_at=now + timedelta(days=90),
            max_attempts=3,
            pass_score=60,
            status="published",
        )
        db.add(activity_2)
        db.flush()

    # 数据字典
    for code, name, description, items in DICT_DEFS:
        dtype = db.query(DictType).filter(DictType.code == code).first()
        if dtype is None:
            dtype = DictType(code=code, name=name, description=description)
            db.add(dtype)
            db.flush()
        existing_values = {
            item.value for item in db.query(DictItem).filter(DictItem.dict_id == dtype.id).all()
        }
        for index, (label, value) in enumerate(items, start=1):
            if value in existing_values:
                continue
            db.add(DictItem(dict_id=dtype.id, label=label, value=value, sort_order=index, enabled=True))

    # 积分规则
    for code, name, event, points, description in POINT_RULE_DEFS:
        if db.query(PointRule).filter(PointRule.code == code).first() is not None:
            continue
        db.add(
            PointRule(
                code=code,
                name=name,
                event=event,
                points=points,
                description=description,
                enabled=True,
            )
        )

    # 徽章
    for code, name, condition_text, icon_slug in BADGE_DEFS:
        if db.query(Badge).filter(Badge.code == code).first() is not None:
            continue
        db.add(
            Badge(
                code=code,
                name=name,
                description=condition_text,
                condition_text=condition_text,
                icon_url=seed_asset_url(icon_slug),
                enabled=True,
            )
        )

    # 系统配置
    _ensure_config(db, "site_title", "自然灾害公众科普", "站点标题")
    _ensure_config(db, "site_logo", seed_asset_url("icon_site_logo"), "站点 Logo 图片地址")
    _ensure_config(db, "site_contact_phone", "010-12345678", "站点联系电话")
    _ensure_config(db, "site_contact_email", "service@natdis.org", "站点联系邮箱")
    _ensure_config(db, "site_footer_text", "普及防灾减灾知识，提升公众应急避险能力", "站点页脚文案")
    share_row = db.query(SystemConfig).filter(SystemConfig.key == "share.config").first()
    share_defaults = {
        "title": "自然灾害公众科普",
        "description": "学习防灾减灾知识，查询避难场所",
        "keywords": "防灾减灾,应急避险,避难场所",
        "share_image": seed_asset_url("share_default"),
        "base_url": "http://localhost:5180",
    }
    if share_row is None:
        db.add(SystemConfig(key="share.config", value=share_defaults, description="站点分享配置"))
    elif isinstance(share_row.value, dict):
        merged = {**share_defaults, **share_row.value}
        if not merged.get("share_image"):
            merged["share_image"] = share_defaults["share_image"]
        if not merged.get("base_url"):
            merged["base_url"] = share_defaults["base_url"]
        share_row.value = merged

    _ensure_config(
        db,
        "quiz.scoring",
        {
            "single": "standard",
            "multiple": "all_or_nothing",
            "judge": "standard",
            "allow_partial": False,
            "description": "单选/判断按标准答案计分，多选默认全对得分",
        },
        "答题评分规则",
    )
    _ensure_config(
        db,
        "quiz.competition",
        {
            "enabled": True,
            "activity_ids": [activity_1.id, activity_2.id],
            "rank_limit": 20,
            "description": "知识竞赛取用户最佳成绩排名",
        },
        "知识竞赛配置",
    )
    _ensure_config(
        db,
        "leaderboard.config",
        {
            "enabled": True,
            "dimension": "score",
            "limit": 20,
            "description": "排行榜默认按最佳答题成绩排序",
        },
        "排行榜配置",
    )

    _ensure_file_records(db, admin)
    db.flush()


def seed_civic(db: Session) -> None:
    """幂等初始化科普系统基础数据。"""
    seed_rbac(db)
    admin = db.query(User).filter(User.username == settings.seed_admin_username).first()
    disaster_map = seed_taxonomy(db)
    if admin is not None:
        seed_public_demo(db, admin, disaster_map)
        seed_foundation_data(db, admin, disaster_map)
    db.commit()
