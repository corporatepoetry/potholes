import { getPermalink } from './utils/permalinks';

export const headerData = {
  links: [
    {
      text: 'The Problem',
      href: getPermalink('/'),
    },
    {
      text: 'Data & Findings',
      href: getPermalink('/findings'),
    },
    {
      text: 'Awareness Campaign',
      href: getPermalink('/advocacy'),
    },
    {
      text: 'Municipal Action',
      href: getPermalink('/municipal-action'),
    },
    {
      text: 'About the Project',
      links: [
        {
          text: 'Introductory Essay',
          href: getPermalink('/essay'),
        },
        {
          text: 'Reflection & Works Cited',
          href: getPermalink('/reflection'),
        },
      ],
    },
  ],
  actions: [
    {
      text: 'Report a Pothole',
      href: 'https://www.stlouis-mo.gov/government/departments/public-safety/neighborhood-stabilization-office/citizens-service-bureau/csb-request-submit.cfm',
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
        { text: 'Awareness Campaign', href: getPermalink('/advocacy') },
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
          href: 'https://www.stlouis-mo.gov/government/departments/public-safety/neighborhood-stabilization-office/citizens-service-bureau/csb-request-submit.cfm',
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
    ENGL 1100 Community Advocacy Project · St. Louis City pothole reporting, 2008–2026 CSB records & U.S. Census data
  `,
};
