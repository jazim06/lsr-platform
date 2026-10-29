import type { TeamMember } from "@/lib/types";

/** Fictional demonstration data. Not real persons, enrolments, or firms. */
export const firm = {
  name: "Raghunathan & Associates",
  descriptor: "Advocates & Legal Consultants",
  address: "No. 18, 2nd Floor, Lalbagh Road, Bengaluru 560027",
  phone: "+91 80 4000 0000",
  email: "chambers@raghunathan-associates.example",
  registration: "Partnership firm (illustrative)",
  workspaceId: "WS-DEMO-01",
};

export const team: TeamMember[] = [
  {
    id: "u1",
    name: "Adv. Meera Raghunathan",
    email: "meera@raghunathan-associates.example",
    role: "firm_admin",
    title: "Managing Partner",
    enrollmentNo: "KAR/0000/2009",
    phone: "+91 98450 00001",
    status: "active",
    lastActive: "2026-10-29T09:12:00+05:30",
  },
  {
    id: "u2",
    name: "Adv. Arjun Deshpande",
    email: "arjun@raghunathan-associates.example",
    role: "advocate",
    title: "Senior Associate",
    enrollmentNo: "KAR/0000/2016",
    phone: "+91 98450 00002",
    status: "active",
    lastActive: "2026-10-29T09:48:00+05:30",
  },
  {
    id: "u3",
    name: "Adv. Kavya Iyer",
    email: "kavya@raghunathan-associates.example",
    role: "advocate",
    title: "Associate",
    enrollmentNo: "KAR/0000/2019",
    status: "active",
    lastActive: "2026-10-28T18:05:00+05:30",
  },
  {
    id: "u4",
    name: "Rohan Shetty",
    email: "rohan@raghunathan-associates.example",
    role: "legal_assistant",
    title: "Legal Assistant",
    status: "active",
    lastActive: "2026-10-29T08:30:00+05:30",
  },
  {
    id: "u5",
    name: "Sneha Kulkarni",
    email: "sneha@raghunathan-associates.example",
    role: "legal_assistant",
    title: "Paralegal",
    status: "invited",
  },
];

/** The demo user shown for each role in the role switcher. */
export const demoUserByRole = {
  firm_admin: "u1",
  advocate: "u2",
  legal_assistant: "u4",
} as const;

export const banks = [
  "Deccan National Bank",
  "Kaveri Co-operative Bank",
  "Western Ghats Housing Finance",
  "Coromandel Bank",
  "Sahyadri Urban Bank",
];
