# Tell the story

Write about the claim. The number, the figure and the source come with it.

![One claim, cited by a paper, a talk and a proposal. All show the same number.](../site/figures/source.svg)

## Ask your agent

> Put the blue-light claim in the results, and the number on a slide with the figure.

> Draft the discussion around these three claims. Don't add numbers of your own.

## In a paper

```markdown
Surviving seedlings were {{blue_minus_white_cm}} cm taller under
blue light \dapper{growth/blue-light#claim-taller}.
```

![The paper's review page: 2.88 is selected, and the panel shows its claim, run and table cell.](../site/shots/review-page.jpg)

The web page marks every number, so you can see what is left to trace:

| Mark | The number |
|---|---|
| traced | matches a claim |
| computed from traced | is calculated from such numbers |
| with a provenance note | has a typed note, which nothing checks |
| typed by hand | has no source |

The PDF and the Word file leave the marks out. So does the web page with
`document-sanity html --publication`.

## In a talk

```markdown
<DataValue var="blue_minus_white_cm" /> cm taller

<FigureImage figure="height_by_light" />
```

![A slide with the number 2.88 cm and the same figure.](../site/shots/slide.jpg)

Slides show a claim's number and figure. They can't cite the claim itself yet.

## More

How to write, style and export: [document-sanity](https://github.com/yakaboskic/document-sanity#readme)
for papers, [presentation-sanity](https://github.com/yakaboskic/presentation-sanity#readme) for
talks.
