import { getPermalink } from './utils/permalinks';

export const headerData = {
  links: [
    {
      text: 'The Problem',
      href: getPermalink('/'),
    },
    {
      text: 'Municipal Action',
      href: getPermalink('/municipal-action'),
    },
    {
      text: 'Data & Findings',
      href: getPermalink('/findings'),
    },
    {
      text: 'About the Project',
      links: [
        {
          text: 'Introductory Essay',
          href: getPermalink('/essay'),
        },
        {
          text: 'Reflection',
          href: getPermalink('/reflection#reflection'),
        },
        {
          text: 'Tooling and Methods Used',
          href: getPermalink('/reflection#notes-on-the-tooling-and-methods-used'),
        },
        {
          text: 'AI/LLM Usage',
          href: getPermalink('/reflection#aillm-usage'),
        },
        {
          text: 'Works Cited',
          href: getPermalink('/reflection#works-cited'),
        },
      ],
    },
  ],
  actions: [
    {
      text: 'Report a Pothole',
      href: 'https://www.stlouis-mo.gov/government/departments/street/street-division/potholes/report-a-pothole.cfm',
      target: '_blank',
    },
  ],
};

export const footerData = {
  links: [
    {
      title: 'The Project',
      links: [
        { text: 'The Problem', href: getPermalink('/') },
        { text: 'Data & Findings', href: getPermalink('/findings') },
        { text: 'Municipal Action', href: getPermalink('/municipal-action') },
      ],
    },
    {
      title: 'About',
      links: [
        { text: 'Introductory Essay', href: getPermalink('/essay') },
        { text: 'Reflection & Works Cited', href: getPermalink('/reflection') },
      ],
    },
    {
      title: 'City Resources',
      links: [
        {
          text: 'CSB service request form',
          href: 'https://www.stlouis-mo.gov/government/departments/street/street-division/potholes/report-a-pothole.cfm',
        },
        {
          text: 'Report by phone: 314-622-4800',
          href: 'tel:+13146224800',
        },
        {
          text: "City's pothole repair map",
          href: 'https://stlcity.maps.arcgis.com/apps/mapviewer/index.html?webmap=f634bd1e65bd4d7e9f92650f47219db4',
        },
      ],
    },
  ],
  secondaryLinks: [],
  socialLinks: [],
  footNote: `
    copyright © 2026 Josh Arnzen
  `,
};
