// Components the Fern MDX pages use without importing them.
import Callout from "./Callout.astro";
import Card from "./Card.astro";
import CardGroup from "./CardGroup.astro";
import Tabs from "./Tabs.astro";
import Tab from "./Tab.astro";
import Accordion from "./Accordion.astro";
import AccordionGroup from "./AccordionGroup.astro";
import Mermaid from "./Mermaid.astro";
import Video from "./Video.astro";
import A from "./A.astro";

export const mdxComponents = { Callout, Card, CardGroup, Tabs, Tab, Accordion, AccordionGroup, Mermaid, Video, a: A };
