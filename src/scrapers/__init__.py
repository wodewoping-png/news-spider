from __future__ import annotations

from .windeurope import WindEuropeScraper
from .base import BaseScraper
from .cnpc_news import CNPCRefiningNewsScraper
from .ccedia import CCEDIAScraper
from .batteries_international import BatteriesInternationalScraper
from .batteries_news import BatteriesNewsScraper
from .batterytechonline import BatteryTechOnlineScraper
from .datacenter_knowledge import DataCenterKnowledgeScraper
from .bjx_storage import BJXStorageScraper
from .electrek import ElectrekScraper
from .electrive import ElectriveScraper
from .energytrend import EnergyTrendScraper
from .generic import GenericListingScraper
from .government_announcements import (
    curated_policy_adapters,
    ForestryPolicyDocumentsScraper,
    GovCnPolicyDocumentsScraper,
    GovCnPolicyInterpretationsScraper,
    LswzPolicyReleasesScraper,
    MemNoticesScraper,
    MiitPublicNoticesScraper,
    MnrNoticesScraper,
    MofcomPolicyReleasesScraper,
    MostNoticesScraper,
    MotPolicyDocumentsScraper,
    NeaAnnouncementsScraper,
    NeaNoticesScraper,
    NdaPolicyReleasesScraper,
    SamrAntitrustNoticesScraper,
)
from .insideevs import InsideEVsScraper
from .industry_press import PESWindScraper, RecyclingInsideScraper
from .inew_frontier import INEWFrontierScraper
from .ieee_spectrum import IEEESpectrumScraper
from .interesting_engineering import InterestingEngineeringScraper
from .multi_page import (
    ChinaNengyuanScraper,
    ChinaNengyuanTechScraper,
    ChinaNengyuanWindScraper,
    H2ViewScraper,
    IDWScraper,
    PerovskiteInfoScraper,
    SolarInEnScraper,
)
from .ne_time import NETimeScraper
from .ncsti_ai import NCSTIArtificialIntelligenceScraper
from .pv_magazine import PVMagazineCIPVScraper, PVMagazineScraper
from .rionews import (
    RIONewsBatteryScraper,
    RIONewsBJXStorageScraper,
    RIONewsChinaEnergyScraper,
    RIONewsInternationalEnergyScraper,
    RIONewsXEVCarScraper,
)
from .science_net import ScienceNetScraper
from .solarbe import SolarbeScraper
from .supply_chain_digital import SupplyChainDigitalScraper
from .testpv import TestPVScraper
from .volta import VoltaFoundationScraper
from .renewables_now import RenewablesNowScraper
from .xinhua_tech import XinhuaTechScraper
from .xmol import XMolScraper
from .tgs4c import TGS4COffshoreScraper


SCRAPER_REGISTRY: dict[str, type[BaseScraper]] = {
    "windeurope—news": WindEuropeScraper,
    "pes—wind press releases": PESWindScraper,
    "recyclinginside—recycling & waste news": RecyclingInsideScraper,
    **{f"中国能源产业发展网—{section}": CCEDIAScraper for section in (
        "煤炭", "油气", "发电", "新能源", "电网", "科技装备", "储能", "氢能", "新能源汽车", "能源头条",
    )},
    "中国石油新闻中心—炼化新材料": CNPCRefiningNewsScraper,
    "ieee spectrum": IEEESpectrumScraper,
    "mtl.inew.cn—学术前沿": INEWFrontierScraper,
    "北京国际科技创新中心—人工智能热点": NCSTIArtificialIntelligenceScraper,
    "中国政府网—最新政策": GovCnPolicyDocumentsScraper,
    "中国政府网—政策解读": GovCnPolicyInterpretationsScraper,
    "国家粮食和物资储备局—政策发布": LswzPolicyReleasesScraper,
    "国家林业和草原局—林草政策": ForestryPolicyDocumentsScraper,
    "electrive": ElectriveScraper,
    "光伏测试网": TestPVScraper,
    "索比光伏": SolarbeScraper,
    "国际能源网": RIONewsInternationalEnergyScraper,
    "中国能源网": RIONewsChinaEnergyScraper,
    "我爱电车网": RIONewsXEVCarScraper,
    "北极星储能网": RIONewsBJXStorageScraper,
    "insideevs": InsideEVsScraper,
    "interesting engineering": InterestingEngineeringScraper,
    "energytrend储能": EnergyTrendScraper,
    "ne时代": NETimeScraper,
    "电池网": RIONewsBatteryScraper,
    "x-mol": XMolScraper,
    "batteries international": BatteriesInternationalScraper,
    "batteries news": BatteriesNewsScraper,
    "data center knowledge": DataCenterKnowledgeScraper,
    "volta foundation": VoltaFoundationScraper,
    "battery tech online": BatteryTechOnlineScraper,
    "supply chain digital": SupplyChainDigitalScraper,
    "electrek": ElectrekScraper,
    "pv magazine": PVMagazineScraper,
    "pv magazine c&i pv": PVMagazineCIPVScraper,
    "renewables now": RenewablesNowScraper,
    "4c offshore": TGS4COffshoreScraper,
    "科学网新闻": ScienceNetScraper,
    "新华网科技": XinhuaTechScraper,
    "h2 view": H2ViewScraper,
    "informationsdienst wissenschaft-idw": IDWScraper,
    "国际太阳能光伏网": SolarInEnScraper,
    "新能源网": ChinaNengyuanTechScraper,
    "perovskite-info": PerovskiteInfoScraper,
    "全球风电网": ChinaNengyuanWindScraper,
    "中国新能源网-新闻": ChinaNengyuanScraper,
    "国家能源局—通知": NeaNoticesScraper,
    "国家能源局—公告": NeaAnnouncementsScraper,
    "工业和信息化部—文件公示": MiitPublicNoticesScraper,
    "科学技术部—通知通告": MostNoticesScraper,
    "自然资源部—通知公告": MnrNoticesScraper,
    "交通运输部—其他政策性文件": MotPolicyDocumentsScraper,
    "商务部—政策发布": MofcomPolicyReleasesScraper,
    "应急管理部—通知公告": MemNoticesScraper,
    "国家数据局—政策发布": NdaPolicyReleasesScraper,
    "市场监管总局—反垄断通知公告": SamrAntitrustNoticesScraper,
}
SCRAPER_REGISTRY.update(curated_policy_adapters())


def get_scraper_class(source_name: str) -> type[BaseScraper]:
    return SCRAPER_REGISTRY.get(source_name.strip().lower(), GenericListingScraper)
