import type { Report, ReportContent } from "@/lib/types";

const standardLimitations = [
  "This report is based solely on photocopies / scanned copies of documents furnished by the bank and the borrower.",
  "No physical inspection of the property or survey measurement has been undertaken by the undersigned.",
  "Revenue and municipal records have not been independently verified at the respective offices.",
];

const c1Content: ReportContent = {
  documentsExamined: [
    { no: 1, title: "Sale Deed (Mother Deed)", date: "11-02-1998", regNo: "JYN-1-02211-1997-98", nature: "Copy" },
    { no: 2, title: "Sale Deed — Nagaraj K. to M/s Sri Sai Developers", date: "18-07-2011", regNo: "JPN-1-01876-2011-12", nature: "Copy" },
    { no: 3, title: "Agreement for Sale", date: "30-09-2026", regNo: "JPN-1-04412-2026-27", nature: "Copy" },
    { no: 4, title: "Encumbrance Certificate (Form 15)", date: "01-04-2003 to 30-09-2026", nature: "Copy" },
    { no: 5, title: "Khata Certificate No. 1123/47/2", date: "—", nature: "Copy" },
    { no: 6, title: "Property tax receipt 2025-26", date: "—", nature: "Copy" },
  ],
  chronology: [
    { period: "1979 – 1998", holder: "Sri. Hanumanthappa", instrument: "Partition deed dated 04-06-1979 (recited, not examined)" },
    { period: "1998 – 2011", holder: "Sri. Nagaraja K.", instrument: "Sale Deed dated 11-02-1998" },
    { period: "2011 – date", holder: "M/s Sri Sai Developers", instrument: "Sale Deed dated 18-07-2011" },
    { period: "Proposed", holder: "Sri. Prakash Venkatesh & Smt. Lakshmi Prakash", instrument: "Agreement for Sale dated 30-09-2026" },
  ],
  particulars: [
    { label: "Survey No.", value: "47/2, JP Nagar 2nd Phase, Bengaluru" },
    { label: "Khata No.", value: "1123/47/2" },
    { label: "Schedule 'B'", value: "Flat No. 304, 3rd Floor, Sri Sai Residency" },
    { label: "Extent", value: "1,240 sq. ft. super built-up; 412 sq. ft. UDS" },
    { label: "Present owner", value: "M/s Sri Sai Developers" },
  ],
  findings: [
    { severity: "warning", text: "Spelling variation in vendor's name ('Nagaraj' / 'Nagaraja'); affidavit of identity recommended." },
  ],
  missingDocuments: [
    "Encumbrance Certificate for 01-04-1996 to 31-03-2003",
    "Occupancy / Completion Certificate",
    "GPA dated 12-03-2010",
  ],
  queries: ["QRY-0142-01 — EC for 1996–2003", "QRY-0142-02 — Occupancy Certificate"],
  observations:
    "Subject to compliance with the requisitions listed above, the chain of title from 1998 appears to flow to the present vendor.",
  conclusion:
    "[Pending advocate conclusion — to be completed after review of outstanding findings.]",
  limitations: standardLimitations,
};

const c4Base: ReportContent = {
  documentsExamined: [
    { no: 1, title: "Sale Deed", date: "14-05-2019", regNo: "HBL-1-00982-2019-20", nature: "Certified copy" },
    { no: 2, title: "Encumbrance Certificate (Form 15)", date: "01-04-1996 to 31-08-2026", nature: "Original" },
    { no: 3, title: "Building licence & sanctioned plan", date: "12-01-2026", nature: "Copy" },
    { no: 4, title: "Property tax receipt 2026-27", date: "02-06-2026", nature: "Copy" },
  ],
  chronology: [
    { period: "1996 – 2019", holder: "Sri. Basavaraj Patil", instrument: "Sale Deed dated 03-03-1996" },
    { period: "2019 – date", holder: "Smt. Sunita Hegde & Sri. Ramesh Hegde", instrument: "Sale Deed dated 14-05-2019" },
  ],
  particulars: [
    { label: "Survey No.", value: "203/2A, Akshay Colony, Hubballi" },
    { label: "Plot", value: "No. 21, 40 ft. × 60 ft." },
    { label: "Present owner", value: "Smt. Sunita Hegde & Sri. Ramesh Hegde" },
  ],
  findings: [],
  missingDocuments: [],
  queries: ["QRY-0129-01 — Building licence renewal (waived by bank)"],
  observations:
    "The borrowers have a clear and marketable title to the schedule property, subject to the creation of a valid mortgage.",
  conclusion:
    "The title of the borrowers is clear and marketable and the property may be accepted as security for the proposed construction loan.",
  limitations: standardLimitations,
};

const c4Amended: ReportContent = {
  ...c4Base,
  documentsExamined: [
    ...c4Base.documentsExamined,
    { no: 5, title: "Encumbrance Certificate (Form 15) — updated", date: "01-09-2026 to 20-10-2026", nature: "Original" },
  ],
  observations:
    "The borrowers have a clear and marketable title to the schedule property. The updated EC furnished on 20-10-2026 discloses no fresh encumbrance.",
  limitations: [
    ...standardLimitations,
    "This amended report supersedes version 1 only to the extent of the updated EC; all other contents remain unchanged.",
  ],
};

export const reports: Report[] = [
  {
    id: "r1",
    ref: "RPT-0142-v1",
    caseId: "c1",
    type: "Legal Scrutiny Report",
    version: 1,
    status: "draft",
    updatedAt: "2026-10-28T18:00:00+05:30",
    preparedBy: "Adv. Arjun Deshpande",
    content: c1Content,
    audit: [
      { at: "2026-10-27T12:00:00+05:30", by: "Adv. Arjun Deshpande", event: "Draft created" },
      { at: "2026-10-28T18:00:00+05:30", by: "Adv. Arjun Deshpande", event: "Observations updated" },
    ],
  },
  {
    id: "r2",
    ref: "RPT-0137-v1",
    caseId: "c3",
    type: "Legal Scrutiny Report",
    version: 1,
    status: "in_review",
    updatedAt: "2026-10-28T17:00:00+05:30",
    preparedBy: "Adv. Arjun Deshpande",
    content: {
      ...c4Base,
      documentsExamined: [
        { no: 1, title: "Gift Deed", date: "02-03-2004", nature: "Copy" },
        { no: 2, title: "RTC / Pahani", date: "2026-27", nature: "Copy" },
      ],
      chronology: [
        { period: "— 2004", holder: "Sri. Abdul Rahim", instrument: "Not examined" },
        { period: "2004 – date", holder: "Sri. Mohammed Irfan", instrument: "Gift Deed dated 02-03-2004" },
      ],
      particulars: [
        { label: "Survey No.", value: "66/1B, Kadri, Mangaluru" },
        { label: "Present owner", value: "Sri. Mohammed Irfan" },
      ],
      missingDocuments: ["Mutation Register extract"],
      queries: ["QRY-0137-01 — MR extract (sent)", "QRY-0137-02 — Tax paid receipt"],
      observations: "Title is traceable to the donor; mutation is yet to be evidenced.",
      conclusion: "[Pending — awaiting response to requisitions.]",
    },
    audit: [
      { at: "2026-10-26T10:00:00+05:30", by: "Adv. Arjun Deshpande", event: "Draft created" },
      { at: "2026-10-28T17:00:00+05:30", by: "Adv. Arjun Deshpande", event: "Submitted for internal review" },
    ],
  },
  {
    id: "r3",
    ref: "RPT-0129-v1",
    caseId: "c4",
    type: "Legal Scrutiny Report",
    version: 1,
    status: "superseded",
    updatedAt: "2026-10-09T15:00:00+05:30",
    preparedBy: "Adv. Meera Raghunathan",
    finalizedAt: "2026-10-09T15:00:00+05:30",
    finalizedBy: "Adv. Meera Raghunathan",
    content: c4Base,
    audit: [
      { at: "2026-10-06T10:00:00+05:30", by: "Adv. Meera Raghunathan", event: "Draft created" },
      { at: "2026-10-09T15:00:00+05:30", by: "Adv. Meera Raghunathan", event: "Finalized (v1)" },
      { at: "2026-10-22T11:00:00+05:30", by: "Adv. Meera Raghunathan", event: "Amendment v2 created" },
      { at: "2026-10-24T16:10:00+05:30", by: "Adv. Meera Raghunathan", event: "Superseded by RPT-0129-v2" },
    ],
  },
  {
    id: "r4",
    ref: "RPT-0129-v2",
    caseId: "c4",
    type: "Legal Scrutiny Report",
    version: 2,
    status: "finalized",
    updatedAt: "2026-10-24T16:10:00+05:30",
    preparedBy: "Adv. Meera Raghunathan",
    finalizedAt: "2026-10-24T16:10:00+05:30",
    finalizedBy: "Adv. Meera Raghunathan",
    parentReportId: "r3",
    amendmentReason: "Bank requested inclusion of updated EC up to 20-10-2026.",
    content: c4Amended,
    audit: [
      { at: "2026-10-22T11:00:00+05:30", by: "Adv. Meera Raghunathan", event: "Amendment created from v1" },
      { at: "2026-10-24T16:10:00+05:30", by: "Adv. Meera Raghunathan", event: "Finalized (v2)" },
    ],
  },
  {
    id: "r5",
    ref: "RPT-0133-v1",
    caseId: "c8",
    type: "Legal Scrutiny Report",
    version: 1,
    status: "finalized",
    updatedAt: "2026-10-21T14:40:00+05:30",
    preparedBy: "Adv. Kavya Iyer",
    finalizedAt: "2026-10-21T14:40:00+05:30",
    finalizedBy: "Adv. Kavya Iyer",
    content: {
      ...c4Base,
      particulars: [
        { label: "Survey No.", value: "9/1, Basavanagudi, Bengaluru" },
        { label: "Schedule", value: "Flat 2A, Gandhi Bazaar Apartments" },
        { label: "Present owner", value: "Sri. K. Raman (vendor)" },
      ],
      chronology: [
        { period: "1994 – 2008", holder: "M/s Basava Builders", instrument: "Sale Deed dated 10-08-1994" },
        { period: "2008 – date", holder: "Sri. K. Raman", instrument: "Sale Deed dated 21-01-2008" },
      ],
      queries: [],
      conclusion:
        "Subject to execution of the sale deed in favour of the borrower, the title is clear and marketable and the property may be accepted as security.",
    },
    audit: [
      { at: "2026-10-18T10:00:00+05:30", by: "Adv. Kavya Iyer", event: "Draft created" },
      { at: "2026-10-21T14:40:00+05:30", by: "Adv. Kavya Iyer", event: "Finalized (v1)" },
    ],
  },
];
