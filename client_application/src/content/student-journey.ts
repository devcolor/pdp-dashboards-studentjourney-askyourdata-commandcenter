/**
 * Student Journey connects PDP to each college's own data, student by student; which data, each college decides.
 * These are examples, from the discovery calls and project briefs. Each needs more than PDP data: a file from the
 * college, and its OK to use it. Tutoring is joined already, as a worked example (`example`: its page).
 */
export const journeyDatasets: { title: string; needs: string; example?: string }[] = [
  {
    title: "Tutoring participation",
    needs: "Who took part in tutoring each year, uploaded by the college, so gateway completion can be compared.",
    example: "/student-journey/tutoring",
  },
  {
    title: "Jenzabar: in-state and on-campus students",
    needs:
      "In-state or out-of-state, on or off campus: likely from Jenzabar, the college's student system. We'll ask what it can export.",
  },
  {
    title: "Tribal affiliation",
    needs: "Campus data, and each college's approval under tribal data sovereignty. It isn't in PDP AR files.",
  },
  {
    title: "Term-to-term enrollment",
    needs: "Each student's terms, from the college's own records. PDP only has fall to fall.",
  },
];
