"""Optional discovery filters. Company descriptions never count as job titles."""

import re
from dataclasses import dataclass
from urllib.parse import unquote, urlsplit

TYPES = {
    "AI & machine learning": "ai|artificial intelligence|machine learning|llm|llms|generative ai|genai",
    "Fintech": "fintech|financial technology|finance|financial services|banking|payments|lending|wealth management",
    "Software": "software|saas|developer tools|enterprise applications|b2b saas",
    "SaaS": "saas|software as a service",
    "Data & analytics": "data analytics|analytics|data science|business intelligence|data infrastructure",
    "Developer tools": "developer tools|devtools|developer infrastructure|developer productivity",
    "Cloud & infrastructure": "cloud|infrastructure|devops|hosting",
    "Cybersecurity": "cybersecurity|cyber security|information security|network security|security software",
    "Healthcare": "healthcare|health tech|healthtech|medical|clinical|digital health",
    "Biotech": "biotech|biotechnology|life sciences|pharma|pharmaceutical",
    "Education": "edtech|education|e learning|elearning|tutoring",
    "E-commerce": "ecommerce|e commerce|online shopping|online retail",
    "Marketplaces": "marketplace|marketplaces",
    "Robotics": "robotics|robots|robot|autonomous systems",
    "Hardware & IoT": "hardware|iot|internet of things|semiconductors|electronics",
    "Gaming": "gaming|games|game development|esports",
    "Climate & energy": "climate|cleantech|clean tech|energy|solar|sustainability|carbon",
    "Logistics": "logistics|delivery|freight|supply chain|shipping",
    "Transportation": "transportation|mobility|automotive|electric vehicles",
    "Real estate": "real estate|proptech|property management",
    "HR & recruiting": "hr tech|hrtech|human resources|recruiting|recruitment|payroll",
    "Marketing & advertising": "marketing|advertising|adtech|martech",
    "Media & entertainment": "media|entertainment|streaming|creator economy",
    "Food & agriculture": "food|agriculture|agtech|farming|foodtech",
    "Travel": "travel|tourism|hospitality",
    "Blockchain & Web3": "blockchain|web3|web 3|crypto|cryptocurrency|defi|decentralized finance|smart contracts|ethereum|bitcoin",
    "Aerospace": "aerospace|space tech|satellites|aviation",
    "Legal tech": "legal tech|legaltech|legal services",
    "Insurance": "insurance|insurtech",
}

ROLES = {
    "Data": "data|analytics|business intelligence",
    "Analyst": "analyst|analysts",
    "Engineering": "engineer|engineers|engineering|developer|developers|swe|sde",
    "Data analyst": "data analyst|data analytics|analytics analyst",
    "Business analyst": "business analyst|business intelligence analyst|bi analyst",
    "Data science": "data scientist|data science",
    "Data engineering": "data engineer|data engineering|analytics engineer",
    "AI & machine learning": "ai|ml|machine learning|deep learning|nlp|computer vision|llm|artificial intelligence",
    "Software engineering": "software engineer|software engineering|software developer|software development|swe|sde",
    "Frontend": "frontend|front end|react developer|ui engineer",
    "Backend": "backend|back end|server side",
    "Full stack": "fullstack|full stack",
    "Web development": "web developer|web development|web engineer",
    "Mobile development": "mobile|android|ios|flutter|react native",
    "DevOps & cloud": "devops|dev ops|cloud|site reliability|sre|platform engineer|infrastructure engineer",
    "Security": "security|cybersecurity|cyber security|appsec",
    "QA & testing": "qa|quality assurance|test engineer|testing|sdet",
    "Hardware & embedded": "hardware|embedded|firmware|electrical engineer",
    "Robotics": "robotics|robot engineer",
    "Product management": "product manager|product management|product owner|apm",
    "Design & UX": "designer|design|ui|ux|user experience",
    "Research": "research|researcher|scientist",
    "Marketing": "marketing|seo|growth|social media",
    "Content writing": "writer|writing|copywriter|content",
    "Sales": "sales|account executive|sdr",
    "Business development": "business development|partnerships|bdr",
    "Operations": "operations|ops|founders office|founder s office",
    "Finance": "finance|financial|accountant|accounting|investment",
    "HR & recruiting": "hr|human resources|recruiter|recruiting|talent acquisition",
    "Customer success": "customer success|customer support|customer experience",
    "Internship": "intern|internship|interns|internships|co op",
}


def matches(value: str, keywords: str) -> bool:
    words = " " + re.sub(r"[^a-z0-9]+", " ", value.lower()) + " "
    return any(f" {term} " in words for term in keywords.split("|"))


def selections(value, options, label):
    # Older clients and saved scans used a single string, with "" meaning any.
    if isinstance(value, str):
        value = [value] if value else []
    if not isinstance(value, (tuple, list)) or any(
        not isinstance(item, str) or item not in options for item in value
    ):
        raise ValueError(f"Unknown {label}.")
    return tuple(dict.fromkeys(value))


@dataclass(frozen=True)
class Filters:
    company_type: tuple[str, ...] = ()
    job_role: tuple[str, ...] = ()

    def __init__(self, company_type=(), job_role=()):
        object.__setattr__(self, "company_type", selections(company_type, TYPES, "company type"))
        object.__setattr__(self, "job_role", selections(job_role, ROLES, "job role"))

    def __bool__(self):
        return bool(self.company_type or self.job_role)

    def company_matches(self, text):
        return not self.company_type or any(matches(text, TYPES[key]) for key in self.company_type)

    @property
    def columns(self) -> tuple[str, ...]:
        return tuple(
            label
            for label, selected in (
                ("Company Type", self.company_type),
                ("Job Role", self.job_role),
            )
            if selected
        )

    def matched_values(self, company) -> tuple[str, ...]:
        """One cell per enabled filter, in the same order as columns."""
        values = []
        if self.company_type:
            tags = company.raw.get("industry_tags", "")
            text = f"{company.industry} {company.niche} {company.description} {tags}"
            values.append(", ".join(k for k in self.company_type if matches(text, TYPES[k])))
        if self.job_role:
            titles = self._titles(company)
            values.append(
                ", ".join(
                    k for k in self.job_role if any(matches(title, ROLES[k]) for title in titles)
                )
            )
        return tuple(values)

    def accepts(self, company):
        return all(self.matched_values(company))

    @staticmethod
    def _titles(company):
        titles = list(company.raw.get("job_titles", []))
        for url in company.job_urls:
            slug = unquote(urlsplit(url).path.rstrip("/").split("/")[-1])
            titles.append(slug.split("-at-")[0])
        return titles
