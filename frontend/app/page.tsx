import { RecentAnalyses } from "@/components/RecentAnalyses";
import { UploadCard } from "@/components/UploadCard";

export default function Home() {
  return (
    <>
      <div className="hero">
        <div className="hero-text">
          <h1>Check supplier farms for deforestation after 2020</h1>
          <p>
            From 30 December 2026, products like coffee, soy and beef sold in the EU must come from land that was not
            deforested after 31 December 2020, and exporters must provide the geolocation of every plot.
          </p>
          <p>
            Upload the polygons of the farms you buy from. Each plot is screened against public deforestation data in
            seconds.
          </p>
          <ol className="steps">
            <li>
              <b>1</b> Upload a GeoJSON with one polygon per supplier plot
            </li>
            <li>
              <b>2</b> PostGIS intersects every plot with deforestation alerts detected after the cut-off
            </li>
            <li>
              <b>3</b> Review flagged plots on the map and export the results
            </li>
          </ol>
        </div>
        <UploadCard />
      </div>

      <div className="section">
        <RecentAnalyses />
      </div>
    </>
  );
}
