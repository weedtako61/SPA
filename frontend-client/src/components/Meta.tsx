import { Helmet } from "react-helmet-async";
import { siteConfig } from "../config/site";

interface MetaProps {
  title: string;
  description: string;
  path?: string;
}

export function Meta({ title, description, path = "/" }: MetaProps) {
  const canonical = `${siteConfig.publicUrl}${path}`;
  return (
    <Helmet>
      <title>{title} | AQUASPA</title>
      <meta name="description" content={description} />
      <link rel="canonical" href={canonical} />
      <meta property="og:title" content={`${title} | AQUASPA`} />
      <meta property="og:description" content={description} />
      <meta property="og:url" content={canonical} />
      <meta property="og:type" content="website" />
      <meta property="og:locale" content="ru_RU" />
    </Helmet>
  );
}
