import type {
  CandidateCategory,
  JobField,
  JobType,
  PsuCategory,
  QualificationLevel,
} from "@/types/job";

export const QUALIFICATION_LEVELS: Array<{
  value: QualificationLevel;
  label: string;
  shortLabel: string;
}> = [
  { value: "10th", label: "10th Pass", shortLabel: "10th" },
  { value: "12th", label: "12th Pass", shortLabel: "12th" },
  { value: "iti", label: "ITI", shortLabel: "ITI" },
  { value: "diploma", label: "Diploma", shortLabel: "Diploma" },
  { value: "graduate", label: "Graduate", shortLabel: "Graduate" },
  { value: "postgraduate", label: "Post Graduate", shortLabel: "Post Grad" },
];

export const SPECIFIC_DEGREES: string[] = [
  "B.Tech/B.E.",
  "MBBS",
  "B.Sc Nursing",
  "B.Pharm",
  "B.Ed",
  "LLB",
];

export const MEDICAL_DEGREES = ["MBBS", "B.Sc Nursing", "B.Pharm"];
export const BED_LAW_DEGREES = ["B.Ed", "LLB"];

export interface QualificationTile {
  id: string;
  title: string;
  subtitle: string;
  queryString: string;
}

export const QUALIFICATION_TILES: QualificationTile[] = [
  {
    id: "10th",
    title: "10th Pass",
    subtitle: "MTS, Constable, Peon",
    queryString: "qual=10th",
  },
  {
    id: "12th",
    title: "12th Pass",
    subtitle: "Clerk, Police, Defence",
    queryString: "qual=12th",
  },
  {
    id: "iti-diploma",
    title: "ITI / Diploma",
    subtitle: "Technician, Loco Pilot",
    queryString: "qual=iti,diploma",
  },
  {
    id: "graduate",
    title: "Graduate",
    subtitle: "SSC, Banking, Clerk",
    queryString: "qual=graduate",
  },
  {
    id: "postgraduate",
    title: "Post Graduate",
    subtitle: "Lecturer, Officer",
    queryString: "qual=postgraduate",
  },
  {
    id: "btech",
    title: "B.Tech / B.E.",
    subtitle: "JE, PSU, Scientist",
    queryString: "degree=B.Tech%2FB.E.",
  },
  {
    id: "medical",
    title: "Medical",
    subtitle: "Nurse, Doctor, Pharmacist",
    queryString: "degree=MBBS,B.Sc%20Nursing,B.Pharm",
  },
  {
    id: "bed-law",
    title: "B.Ed / Law",
    subtitle: "Teacher, Legal Officer",
    queryString: "degree=B.Ed,LLB",
  },
];

export const JOB_FIELDS: JobField[] = [
  "Railways",
  "Banking",
  "SSC",
  "UPSC",
  "Defence",
  "Police",
  "Teaching",
  "PSU",
  "Health",
  "State PSC",
];

export const POPULAR_FIELDS: JobField[] = [
  "SSC",
  "Railways",
  "Banking",
  "Police",
  "Teaching",
];

export const PSU_CATEGORIES: Array<{ value: PsuCategory; label: string }> = [
  { value: "maharatna", label: "Maharatna" },
  { value: "navratna", label: "Navratna" },
  { value: "miniratna-1", label: "Miniratna I" },
  { value: "miniratna-2", label: "Miniratna II" },
  { value: "other", label: "Other PSU" },
];

export const JOB_TYPES: Array<{ value: JobType; label: string }> = [
  { value: "regular", label: "Regular" },
  { value: "contract", label: "Contract" },
  { value: "apprentice", label: "Apprentice" },
];

export const CANDIDATE_CATEGORIES: CandidateCategory[] = [
  "General",
  "OBC",
  "SC",
  "ST",
  "EWS",
];

export const INDIAN_STATES_AND_UTS: string[] = [
  "Andaman and Nicobar Islands",
  "Andhra Pradesh",
  "Arunachal Pradesh",
  "Assam",
  "Bihar",
  "Chandigarh",
  "Chhattisgarh",
  "Dadra and Nagar Haveli and Daman and Diu",
  "Delhi",
  "Goa",
  "Gujarat",
  "Haryana",
  "Himachal Pradesh",
  "Jammu and Kashmir",
  "Jharkhand",
  "Karnataka",
  "Kerala",
  "Ladakh",
  "Lakshadweep",
  "Madhya Pradesh",
  "Maharashtra",
  "Manipur",
  "Meghalaya",
  "Mizoram",
  "Nagaland",
  "Odisha",
  "Puducherry",
  "Punjab",
  "Rajasthan",
  "Sikkim",
  "Tamil Nadu",
  "Telangana",
  "Tripura",
  "Uttar Pradesh",
  "Uttarakhand",
  "West Bengal",
];

export const ITEMS_PER_PAGE = 10;

// Telegram channel URL configured in Stage 5 once created; kept safe/placeholder until then.
export const TELEGRAM_CHANNEL_URL = "";
